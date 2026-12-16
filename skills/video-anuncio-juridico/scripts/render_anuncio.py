#!/usr/bin/env python3
"""Gera vídeos de anúncio (MP4) a partir de um roteiro em JSON.

Uso:
    python render_anuncio.py roteiro.json --saida pasta/ [--formatos 9x16,16x9] [--sem-voz] [--rascunho]

O roteiro (veja exemplos/roteiro-exemplo.json) traz as cenas, a fala de cada uma
(locução automática via edge-tts, quando houver internet) e a assinatura do escritório.

Saídas por formato: <slug>_<formato>.mp4, capa_<slug>_<formato>.jpg e <slug>.srt.
Depende só de Pillow, numpy e ffmpeg. edge-tts é opcional (locução).
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ilustracoes  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
FONTES = os.path.join(AQUI, "..", "assets", "fonts")
FPS = 30

# Paleta do escritório: só cinza-escuro e dourado (nunca vermelho ou azul).
PRETO = (26, 26, 26)
GRAFITE = (38, 38, 40)
CINZA_CLARO = (200, 200, 200)
BRANCO = (245, 245, 242)
DOURADO = (201, 162, 74)
DOURADO_ESCURO = (138, 104, 36)
DOURADO_CLARO = (247, 226, 160)

FORMATOS = {
    # largura, altura, zona segura (topo, base) onde o texto pode ficar
    "9x16": (1080, 1920, 260, 1480),
    "16x9": (1920, 1080, 70, 960),
    "1x1": (1080, 1080, 70, 960),
    "4x5": (1080, 1350, 90, 1180),
}


# ---------------------------------------------------------------- utilidades
def fonte(peso, tam):
    nomes = {"regular": "Poppins-Regular.ttf", "semibold": "Poppins-SemiBold.ttf",
             "bold": "Poppins-Bold.ttf", "extrabold": "Poppins-ExtraBold.ttf"}
    caminho = os.path.join(FONTES, nomes[peso])
    if not os.path.exists(caminho):
        caminho = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return ImageFont.truetype(caminho, tam)


def slug(txt):
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", txt.lower()).strip("-")[:50] or "anuncio"


def quebrar(texto, f, largura_max):
    """Quebra o texto em linhas que caibam em largura_max (respeita \\n manual)."""
    linhas = []
    for paragrafo in texto.split("\n"):
        atual = ""
        for palavra in paragrafo.split():
            teste = (atual + " " + palavra).strip()
            if f.getlength(teste) <= largura_max or not atual:
                atual = teste
            else:
                linhas.append(atual)
                atual = palavra
        if atual:
            linhas.append(atual)
    return linhas


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def gradiente_dourado(w, h):
    """Dourado espelhado: claro -> dourado -> brilho no meio -> dourado escuro."""
    paradas = [(0.0, DOURADO_CLARO), (0.35, DOURADO), (0.5, (255, 240, 190)),
               (0.62, DOURADO), (1.0, DOURADO_ESCURO)]
    ys = np.linspace(0, 1, h)
    cor = np.zeros((h, 3))
    for i in range(len(paradas) - 1):
        a, ca = paradas[i]
        b, cb = paradas[i + 1]
        m = (ys >= a) & (ys <= b)
        t = ((ys[m] - a) / (b - a))[:, None]
        cor[m] = np.array(ca) * (1 - t) + np.array(cb) * t
    arr = np.repeat(cor[:, None, :], w, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def caixa_texto(linha, f):
    """bbox com altura fixa por fonte (acentos e descendentes), para as linhas ficarem alinhadas."""
    l, _, r, _ = f.getbbox(linha)
    _, t, _, b = f.getbbox("ÁÉÇÃgjpqy|")
    return l, t, r, b


def texto_dourado(linha, f, pad_x=0, pad_y=0):
    """Imagem RGBA com o texto em dourado espelhado."""
    l, t, r, b = caixa_texto(linha, f)
    w, h = r - l + 2 * pad_x, b - t + 2 * pad_y
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((pad_x - l, pad_y - t), linha, font=f, fill=255)
    img = gradiente_dourado(w, h).convert("RGBA")
    img.putalpha(mask)
    return img


def texto_simples(linha, f, cor, sombra=True):
    l, t, r, b = caixa_texto(linha, f)
    w, h = r - l + 8, b - t + 8
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if sombra:
        d.text((4 - l, 6 - t), linha, font=f, fill=(0, 0, 0, 150))
    d.text((2 - l, 2 - t), linha, font=f, fill=cor + (255,))
    return img


def texto_misto(linha, f, destaque=""):
    """Linha em branco com as palavras do destaque em dourado espelhado (funciona mesmo
    quando o destaque foi quebrado em duas linhas)."""
    alvo = {re.sub(r"\W", "", w.lower()) for w in destaque.split()}
    base = texto_simples(linha, f, BRANCO)
    if not alvo:
        return base
    l, t, r, b = caixa_texto(linha, f)
    img = Image.new("RGBA", base.size, (0, 0, 0, 0))
    x = 2 - l
    for n, palavra in enumerate(linha.split(" ")):
        pedaco = palavra + (" " if n < len(linha.split(" ")) - 1 else "")
        if re.sub(r"\W", "", palavra.lower()) in alvo:
            ouro = texto_dourado(palavra, f)
            pl = caixa_texto(palavra, f)[0]
            img.alpha_composite(ouro, (max(0, int(x + pl)), 2))
        else:
            ImageDraw.Draw(img).text((x + 2, 6 - t), palavra, font=f, fill=(0, 0, 0, 150))
            ImageDraw.Draw(img).text((x, 2 - t), palavra, font=f, fill=BRANCO + (255,))
        x += f.getlength(pedaco)
    return img


def caixa_headline(linha, f, borda_dourada=False):
    """Linha de headline: caixa preta (#1A1A1A) com letra dourada espelhada."""
    txt = texto_dourado(linha, f)
    px, py = int(f.size * 0.45), int(f.size * 0.32)
    w, h = txt.width + 2 * px, txt.height + 2 * py
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=int(f.size * 0.18), fill=PRETO + (240,),
                        outline=(DOURADO + (255,)) if borda_dourada else None, width=3)
    img.alpha_composite(txt, (px, py))
    return img


# ---------------------------------------------------------------- elementos
class Elemento:
    """Imagem RGBA posicionada que entra com animação num instante da cena."""

    def __init__(self, img, x, y, entra=0.0, anim="sobe", dur=0.45):
        self.img, self.x, self.y = img, int(x), int(y)
        self.entra, self.anim, self.dur = entra, anim, dur

    def desenhar(self, canvas, t):
        p = (t - self.entra) / self.dur
        if p <= 0:
            return
        k = ease_out(p)
        img, x, y = self.img, self.x, self.y
        if self.anim == "sobe":
            y += int((1 - k) * 50)
        elif self.anim == "zoom" and k < 1:
            s = 0.75 + 0.25 * k
            nw, nh = max(1, int(img.width * s)), max(1, int(img.height * s))
            x += (img.width - nw) // 2
            y += (img.height - nh) // 2
            img = img.resize((nw, nh), Image.LANCZOS)
        elif self.anim == "esquerda":
            x -= int((1 - k) * 80)
        if k < 1:
            img = img.copy()
            img.putalpha(img.getchannel("A").point(lambda v: int(v * k)))
        canvas.alpha_composite(img, (x, y))


def empilhar(imgs, W, y_centro, espaco, entra0=0.0, passo=0.35, anim="sobe", alinhar="centro", x0=None):
    altura = sum(i.height for i in imgs) + espaco * (len(imgs) - 1)
    y = int(y_centro - altura / 2)
    els = []
    for n, img in enumerate(imgs):
        x = (W - img.width) // 2 if alinhar == "centro" else x0
        els.append(Elemento(img, x, y, entra0 + n * passo, anim))
        y += img.height + espaco
    return els, altura


# ---------------------------------------------------------------- cenas
def fundo_base(W, H):
    """Grafite com vinheta suave e leve brilho dourado no alto."""
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy = W / 2, H * 0.38
    dist = np.sqrt(((xx - cx) / W) ** 2 + ((yy - cy) / H) ** 2)
    v = np.clip(1 - dist * 1.3, 0, 1)[..., None]
    base = np.array((40, 40, 42)) * (1 - v) + np.array((70, 68, 66)) * v
    brilho = np.clip(1 - dist * 2.6, 0, 1)[..., None] * 0.22
    base = base * (1 - brilho) + np.array(DOURADO) * brilho
    return Image.fromarray(base.astype(np.uint8), "RGB")


def preparar_imagem(caminho, W, H):
    img = Image.open(caminho).convert("RGB")
    esc = max(W * 1.12 / img.width, H * 1.12 / img.height)
    img = img.resize((int(img.width * esc), int(img.height * esc)), Image.LANCZOS)
    # escurece e dessatura um pouco para o texto ler bem (paleta sóbria)
    cinza = img.convert("L").convert("RGB")
    img = Image.blend(img, cinza, 0.35)
    escuro = Image.new("RGB", img.size, PRETO)
    return Image.blend(img, escuro, 0.62)


def fundo_quadro(cena_fundo, W, H, t, dur):
    if cena_fundo is None:
        return None
    img = cena_fundo
    # Ken Burns: zoom lento de 1.00 a 1.08
    z = 1 + 0.08 * (t / max(dur, 0.1))
    s = min(img.width / W, img.height / H) / z
    cw, ch = int(W * s), int(H * s)
    x0, y0 = (img.width - cw) // 2, (img.height - ch) // 2
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)


def carregar_logo(caminho, altura=None, largura=None):
    """Logo em RGBA. Logo em fundo branco (JPG) vira transparente sem halo claro: a transparência sai
    de quanto cada pixel se afasta do branco, e a cor é "desmisturada" do branco."""
    img = Image.open(caminho).convert("RGBA")
    arr = np.array(img).astype(np.float32)
    if arr[..., 3].min() == 255:
        rgb = arr[..., :3]
        dist = 255 - rgb.min(axis=2)  # 0 = branco puro
        a = np.clip((dist - 12) / 110.0, 0, 1)
        cor = (rgb - (1 - a[..., None]) * 255) / np.maximum(a[..., None], 1e-3)
        arr[..., :3] = np.clip(cor, 0, 255)
        arr[..., 3] = a * 255
        img = Image.fromarray(arr.astype(np.uint8), "RGBA")
    caixa = img.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
    if caixa:
        img = img.crop(caixa)
    esc = (largura / img.width) if largura else (altura / img.height)
    return img.resize((max(1, int(img.width * esc)), max(1, int(img.height * esc))), Image.LANCZOS)


def layout_ilustracao(fmt, tipo):
    """(tamanho_px, centro, topo_do_texto) da ilustração; topo_do_texto só vale no vertical."""
    W, H, topo, base = FORMATOS[fmt]
    if H > W:
        u = W / 1080
        if tipo == "cta":
            return int(500 * u), (W / 2, topo + 250 * u), topo + 520 * u
        return int(720 * u), (W / 2, topo + 370 * u), topo + 730 * u
    u = H / 1080
    return int(660 * u), (W * 0.25, H / 2), None


def montar_cena(cena, fmt, marca):
    W, H, topo, base = FORMATOS[fmt]
    vertical = H > W
    larg = W * (0.84 if vertical else 0.70)
    meio = (topo + base) / 2
    tipo = cena.get("tipo", "texto")
    u = W / 1080 if vertical else H / 1080  # unidade de escala
    els = []
    AX, AW, tam = 0, W, 1.0  # área do texto (desloca quando há ilustração)
    if cena.get("ilustracao") or cena.get("fotos") or cena.get("antes") or cena.get("videos"):
        if vertical:
            meio = (layout_ilustracao(fmt, tipo)[2] + base) / 2
            tam = 0.92 if tipo != "cta" else 0.86
        else:
            AX, AW, tam = int(W * 0.46), int(W * 0.50), 0.88
            larg = AW * 0.94

    def F(peso, n):
        return fonte(peso, int(n * u * tam))

    if tipo == "gancho":
        f = F("bold", 74 if vertical else 76)
        linhas = quebrar(cena["texto"].upper(), f, larg - 2 * f.size * 0.45)
        imgs = [caixa_headline(l, f) for l in linhas]
        e, _ = empilhar(imgs, AW, meio - 20 * u, int(14 * u), 0.0, 0.18, "zoom")
        els += e

    elif tipo == "texto":
        f = F("bold", 64)
        linhas = quebrar(cena["texto"], f, larg)
        imgs = [texto_misto(l, f, cena.get("destaque", "")) for l in linhas]
        e, alt = empilhar(imgs, AW, meio, int(10 * u), 0.15, 0.22, "sobe")
        if cena.get("titulo"):
            ft = F("semibold", 40)
            tit = texto_simples(cena["titulo"].upper(), ft, DOURADO, sombra=False)
            els.append(Elemento(tit, (AW - tit.width) // 2, meio - alt / 2 - tit.height - 40 * u, 0.0, "sobe"))
        els += e

    elif tipo == "lista":
        fn = F("extrabold", 66)
        fi = F("semibold", 48)
        ft = F("bold", 54)
        linhas_t = quebrar(cena["titulo"].upper(), ft, larg) if cena.get("titulo") else []
        alt_t = len(linhas_t) * ft.size * 1.3 + (40 * u if linhas_t else 0)
        itens = cena["itens"]
        linhas_por_item = [quebrar(i, fi, larg - 130 * u * tam) for i in itens]
        alt_item = [len(ls) * fi.size * 1.25 for ls in linhas_por_item]
        total = sum(alt_item) + 44 * u * tam * (len(itens) - 1)
        y = meio - (total + alt_t) / 2
        for n, l in enumerate(linhas_t):
            tit = texto_dourado(l, ft, 4, 4)
            els.append(Elemento(tit, (AW - tit.width) // 2, y + n * ft.size * 1.3, 0.0, "sobe"))
        y += alt_t
        x0 = (AW - larg) / 2
        passo = cena.get("intervalo", max(0.6, (cena.get("_dur", 6) - 1.0) / max(1, len(itens))))
        for n, (item, ls) in enumerate(zip(itens, linhas_por_item)):
            ent = 0.3 + n * passo
            num = texto_dourado(f"{n + 1}º", fn, 2, 2)
            els.append(Elemento(num, x0, y - 6 * u, ent, "esquerda"))
            yy = y
            for l in ls:
                im = texto_simples(l, fi, BRANCO)
                els.append(Elemento(im, x0 + 130 * u * tam, yy, ent + 0.08, "esquerda"))
                yy += fi.size * 1.25
            y += alt_item[n] + 44 * u * tam

    elif tipo == "numero":
        tam_num = 230 if vertical else 210
        fn = F("extrabold", tam_num)
        while fn.getlength(cena["destaque"]) > larg and tam_num > 60:
            tam_num -= 8
            fn = F("extrabold", tam_num)
        num = texto_dourado(cena["destaque"], fn, 6, 6)
        f = F("semibold", 54)
        linhas = [texto_simples(l, f, BRANCO) for l in quebrar(cena.get("texto", ""), f, larg)]
        alt = num.height + 40 * u + sum(i.height + 8 * u for i in linhas)
        y = meio - alt / 2
        els.append(Elemento(num, (AW - num.width) // 2, y, 0.05, "zoom", 0.55))
        y += num.height + 40 * u
        for n, im in enumerate(linhas):
            els.append(Elemento(im, (AW - im.width) // 2, y, 0.5 + n * 0.18, "sobe"))
            y += im.height + 8 * u

    elif tipo == "cta":
        fnome = F("bold", 62)
        farea = F("regular", 36)
        foab = F("regular", 26)
        fcta = F("bold", 46)
        blocos = []
        if cena.get("texto"):
            fch = F("bold", 58)
            for l in quebrar(cena["texto"], fch, larg):
                blocos.append((texto_simples(l, fch, BRANCO), 0.0))
            blocos.append((Image.new("RGBA", (1, int(30 * u))), 0.0))
        for n, extra in enumerate(cena.get("extras", [])):
            fx = F("semibold", 40)
            for l in quebrar(extra, fx, larg):
                blocos.append((texto_misto(l, fx, cena.get("destaque", "")), 0.15 + n * 0.15))
        if cena.get("extras"):
            blocos.append((Image.new("RGBA", (1, int(30 * u))), 0.3))
        if marca.get("logo"):
            blocos.append((carregar_logo(marca["logo"], largura=min(larg * 0.62, 520 * u)), 0.35))
        else:
            blocos.append((texto_dourado(marca["nome"].upper(), fnome, 4, 4), 0.35))
        if marca.get("area"):
            blocos.append((texto_simples(marca["area"], farea, CINZA_CLARO), 0.5))
        if marca.get("oab"):
            blocos.append((texto_simples(marca["oab"], foab, CINZA_CLARO, sombra=False), 0.6))
        blocos.append((Image.new("RGBA", (1, int(50 * u))), 0.6))
        botao = caixa_headline(cena.get("botao", "AGENDE A ANÁLISE DO SEU CASO").upper(), fcta, True)
        blocos.append((botao, 0.9))
        if marca.get("contato"):
            blocos.append((Image.new("RGBA", (1, int(24 * u))), 0.9))
            blocos.append((texto_simples(marca["contato"], farea, BRANCO), 1.1))
        alt = sum(b[0].height + 10 * u for b in blocos)
        y = meio - alt / 2
        for img, ent in blocos:
            els.append(Elemento(img, (AW - img.width) // 2, y, ent, "zoom" if img is botao else "sobe"))
            y += img.height + 10 * u
    else:
        raise ValueError(f"tipo de cena desconhecido: {tipo}")
    for e in els:
        e.x += AX
    if cena.get("rodape"):  # aviso pequeno (ex.: imagens ilustrativas, valores sem custos)
        fr = fonte("regular", int(28 * u))
        im = texto_simples(cena["rodape"], fr, BRANCO, sombra=True)
        im.putalpha(im.getchannel("A").point(lambda v: int(v * 0.85)))
        if vertical:
            els.append(Elemento(im, (W - im.width) // 2, base + 190 * u, 0.3, "sobe"))
        else:  # no 16:9 o aviso vai no canto superior direito, longe da legenda
            els.append(Elemento(im, W - im.width - int(40 * u), int(30 * u), 0.3, "sobe"))
    return els


def legenda_img(texto, fmt):
    W, H, topo, base = FORMATOS[fmt]
    vertical = H > W
    u = W / 1080 if vertical else H / 1080
    f = fonte("bold", int(52 * u))
    linhas = quebrar(texto, f, W * (0.86 if vertical else 0.66))
    lh = int(f.size * 1.3)
    w = int(max(f.getlength(l) for l in linhas) + 48 * u)
    h = lh * len(linhas) + int(28 * u)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=int(16 * u), fill=(0, 0, 0, 185))
    for n, l in enumerate(linhas):
        lw = f.getlength(l)
        d.text(((w - lw) / 2, 12 * u + n * lh), l, font=f, fill=BRANCO + (255,))
    y = (base + 40 * u) if vertical else (H - h - 40 * u)
    return img, (W - w) // 2, int(y)


def legendas_da_cena(c):
    ini = c.get("_fala_ini", 0.0)
    dur = c.get("_fala_dur", c["_dur"])
    texto = c.get("legenda") or c.get("fala", "")  # "legenda" = como escrever (ex.: R$ 179 mil)
    return [(a + ini, b + ini, txt) for a, b, txt in blocos_legenda(texto, dur)]


def blocos_legenda(fala, dur, max_palavras=6):
    """Divide a fala em pedaços curtos, com tempo proporcional ao nº de caracteres."""
    frases = [f for f in re.split(r"(?<=[.!?])\s+", fala.strip()) if f]
    if not frases:
        return []
    pedacos = []
    for frase in frases:
        ws = frase.split()
        n = math.ceil(len(ws) / max_palavras)  # pedaços equilibrados, sem sobrar palavra solta
        tam = math.ceil(len(ws) / n)
        pedacos += [" ".join(ws[i:i + tam]) for i in range(0, len(ws), tam)]
    total = sum(len(p) for p in pedacos)
    t, out = 0.0, []
    for p in pedacos:
        d = dur * len(p) / total
        out.append((t, t + d, p))
        t += d
    return out


# ---------------------------------------------------------------- áudio
def duracao_audio(caminho):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", caminho], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def gerar_voz(texto, voz, velocidade, destino):
    exe = shutil.which("edge-tts")
    cmd = [exe] if exe else [sys.executable, "-m", "edge_tts"]
    cmd += ["--voice", voz, f"--rate={velocidade}", "--text", texto, "--write-media", destino]
    env = dict(os.environ)
    proxy = env.get("HTTPS_PROXY") or env.get("https_proxy")
    if proxy:  # o aiohttp do edge-tts não lê o proxy sozinho
        cmd += ["--proxy", proxy]
    ca = "/root/.ccr/ca-bundle.crt"
    if proxy and os.path.exists(ca) and "SSL_CERT_FILE" not in env:
        env["SSL_CERT_FILE"] = ca
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=90, env=env)
        ok = r.returncode == 0 and os.path.exists(destino) and os.path.getsize(destino) > 1000
        if ok:  # corta o silêncio do começo e do fim (deixa o ritmo do vídeo mais rápido)
            limpo = destino.replace(".mp3", "_limpo.wav")
            f = "silenceremove=start_periods=1:start_threshold=-45dB"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", destino, "-af",
                            f"{f},areverse,{f},areverse", limpo], check=True)
            os.replace(limpo, destino.replace(".mp3", ".wav"))
        return ok
    except Exception:
        return False


def dividir_gravacao(arquivo, cenas, tmp):
    """Divide a gravação da própria advogada (uma tomada, com pausa entre os trechos) em um
    pedaço por cena, cortando nas pausas mais longas. Sem pausas suficientes, divide pelo
    tamanho do texto de cada fala."""
    total = duracao_audio(arquivo)
    r = subprocess.run(["ffmpeg", "-i", arquivo, "-af", "silencedetect=n=-35dB:d=0.35", "-f", "null", "-"],
                       capture_output=True, text=True)
    ini = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", r.stderr)]
    fim = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", r.stderr)]
    pausas = [(b - a, a, b) for a, b in zip(ini, fim) if a > 0.3 and b < total - 0.3]
    n = len(cenas)
    if len(pausas) >= n - 1:
        escolhidas = sorted(sorted(pausas, reverse=True)[:n - 1], key=lambda x: x[1])
        inicios = [0.0] + [b - 0.05 for _, a, b in escolhidas]
        fins = [a + 0.08 for _, a, b in escolhidas] + [total]
    else:
        print("AVISO: poucas pausas na gravação; dividindo pelo tamanho do texto.", file=sys.stderr)
        pesos = [max(1, len(c.get("fala", ""))) for c in cenas]
        acc, cortes = 0, []
        for p_ in pesos[:-1]:
            acc += p_
            cortes.append(total * acc / sum(pesos))
        inicios, fins = [0.0] + cortes, cortes + [total]
    partes = []
    f = "silenceremove=start_periods=1:start_threshold=-40dB"
    for i in range(n):
        out = os.path.join(tmp, f"dra{i}.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", arquivo, "-ss", f"{inicios[i]:.3f}",
                        "-to", f"{fins[i]:.3f}", "-af", f"highpass=f=80,{f},areverse,{f},areverse",
                        "-ar", "48000", out], check=True)
        partes.append(out)
    return partes


def montar_audio(trechos, total, musica, saida, tmp):
    """trechos: [(inicio_s, arquivo)]. Gera trilha final normalizada a -14 LUFS."""
    if not trechos and not musica:
        return None
    entradas, filtros, rotulos = [], [], []
    for n, (ini, arq) in enumerate(trechos):
        entradas += ["-i", arq]
        ms = int(ini * 1000)
        filtros.append(f"[{n}:a]aresample=48000,adelay={ms}|{ms},apad[v{n}]")
        rotulos.append(f"[v{n}]")
    if musica:
        k = len(trechos)
        entradas += ["-stream_loop", "-1", "-i", musica]
        vol = "0.12" if trechos else "0.6"
        filtros.append(f"[{k}:a]aresample=48000,volume={vol},afade=t=out:st={max(0, total - 1.5)}:d=1.5[m]")
        rotulos.append("[m]")
    mix = f"{''.join(rotulos)}amix=inputs={len(rotulos)}:normalize=0:duration=longest," \
          f"atrim=0:{total},loudnorm=I=-14:TP=-1.5:LRA=11[out]"
    filtros.append(mix)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", ";".join(filtros),
           "-map", "[out]", "-ar", "48000", "-ac", "2", saida]
    subprocess.run(cmd, check=True)
    return saida


# ---------------------------------------------------------------- render
def srt_tempo(s):
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)):03d}"


# ---------------------------------------------------------------- fotos (imóveis)
_cache_fotos = {}


def preparar_foto(caminho, W, H):
    """Foto em tela cheia (cobre o quadro com folga para o movimento), levemente realçada."""
    chave = (caminho, W, H)
    if chave not in _cache_fotos:
        img = Image.open(caminho)
        try:
            from PIL import ImageOps
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass
        img = img.convert("RGB")
        esc = max(W * 1.18 / img.width, H * 1.18 / img.height)
        img = img.resize((int(img.width * esc), int(img.height * esc)), Image.LANCZOS)
        img = ImageEnhance.Brightness(img).enhance(1.18)
        img = ImageEnhance.Contrast(img).enhance(1.10)
        img = ImageEnhance.Color(img).enhance(1.15)
        _cache_fotos[chave] = img
    return _cache_fotos[chave]


def quadro_foto(img, W, H, t, dur, modo=0):
    """Movimento de câmera sobre a foto: 0 aproxima, 1 afasta, 2 desliza p/ direita, 3 desliza p/ cima."""
    p = max(0.0, min(1.0, t / max(dur, 0.1)))
    z = {0: 1 + 0.20 * p, 1: 1.20 - 0.20 * p}.get(modo % 4, 1.08)
    s = min(img.width / W, img.height / H) / z
    cw, ch = int(W * s), int(H * s)
    folga_x, folga_y = img.width - cw, img.height - ch
    x0, y0 = folga_x / 2, folga_y / 2
    if modo % 4 == 2:
        x0 = folga_x * (0.15 + 0.7 * p)
    elif modo % 4 == 3:
        y0 = folga_y * (0.85 - 0.7 * p)
    x0, y0 = int(x0), int(y0)
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)


_cache_sombra = {}


def sombra_foto(fmt):
    """Escurece a área do texto (embaixo no 9:16, à direita no 16:9) e um pouco o topo."""
    if fmt not in _cache_sombra:
        W, H = FORMATOS[fmt][:2]
        if H > W:
            y = np.linspace(0, 1, H)
            a = np.clip((y - 0.40) / 0.10, 0, 1) * 185 + np.clip((0.14 - y) / 0.14, 0, 1) * 85
            alfa = np.repeat(a[:, None], W, axis=1)
        else:
            x = np.linspace(0, 1, W)
            a = np.clip((x - 0.38) / 0.14, 0, 1) * 185
            alfa = np.repeat(a[None, :], H, axis=0)
        arr = np.zeros((H, W, 4), np.uint8)
        arr[..., :3] = PRETO
        arr[..., 3] = alfa.astype(np.uint8)
        _cache_sombra[fmt] = Image.fromarray(arr, "RGBA")
    return _cache_sombra[fmt]


def etiqueta(txt, fmt, dourada):
    W, H = FORMATOS[fmt][:2]
    u = W / 1080 if H > W else H / 1080
    f = fonte("bold", int(40 * u))
    if dourada:
        return caixa_headline(txt, f, True)
    l, t, r, b = caixa_texto(txt, f)
    px, py = int(f.size * 0.45), int(f.size * 0.3)
    img = Image.new("RGBA", (r - l + 2 * px, b - t + 2 * py), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=int(8 * u), fill=PRETO + (220,))
    d.text((px - l, py - t), txt, font=f, fill=CINZA_CLARO + (255,))
    return img


def fundo_fotos(c, fmt, t, dur):
    """Fundo das cenas de imóvel: sequência de fotos ou transição antes/depois."""
    W, H, topo, base = FORMATOS[fmt]
    vertical = H > W
    u = W / 1080 if vertical else H / 1080
    if c.get("antes"):
        A = quadro_foto(preparar_foto(c["antes"], W, H), W, H, t, dur, 0)
        B = quadro_foto(preparar_foto(c["depois"], W, H), W, H, t, dur, 0)
        tw = c.get("virada", dur * 0.42)
        k = max(0.0, min(1.0, (t - tw) / 0.8))
        k = k * k * (3 - 2 * k)
        wx = int(W * k)
        frame = A.convert("RGBA")
        if wx > 0:
            frame.paste(B.crop((0, 0, wx, H)), (0, 0))
        frame.alpha_composite(sombra_foto(fmt))
        if 0 < k < 1:
            ImageDraw.Draw(frame).rectangle([wx - int(4 * u), 0, wx + int(4 * u), H], fill=DOURADO_CLARO + (255,))
        lab = etiqueta("DEPOIS" if k >= 0.5 else "ANTES", fmt, k >= 0.5)
        lx = int(40 * u) if vertical else int(40 * u)
        ly = int(topo + 10 * u) if vertical else int(110 * u)
        frame.alpha_composite(lab, (lx, ly))
        return frame
    fotos = c["fotos"]
    n_planos = max(len(fotos), int(math.ceil(dur / 1.6)))
    seg = dur / n_planos
    plano = min(n_planos - 1, int(t / seg))
    t_loc = t - plano * seg
    idx = plano % len(fotos)
    img = quadro_foto(preparar_foto(fotos[idx], W, H), W, H, t_loc, seg, c.get("_modo0", 0) + plano)
    frame = img.convert("RGBA")
    if t_loc < 0.18 and plano > 0:  # corte com leve flash
        a = int(120 * (1 - t_loc / 0.18))
        frame.alpha_composite(Image.new("RGBA", frame.size, (255, 255, 255, a)))
    frame.alpha_composite(sombra_foto(fmt))
    return frame


class ClipeVideo:
    """Lê um vídeo (banco de imagens) quadro a quadro, já recortado para o formato, em 30 fps.
    Se o clipe for mais curto que a cena, ele volta ao começo."""

    def __init__(self, caminho, W, H, inicio=0.0, lento=1.0):
        self.caminho, self.W, self.H, self.inicio, self.lento = caminho, W, H, inicio, lento
        self.proc = None
        self._abrir()

    def _abrir(self):
        if self.proc:
            self.proc.kill()
        filtro = (f"setpts={self.lento}*PTS,fps={FPS},scale={self.W}:{self.H}:force_original_aspect_ratio=increase,"
                  f"crop={self.W}:{self.H},eq=contrast=1.05:saturation=0.85,colorbalance=rs=0.04:bs=-0.04")
        self.proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(self.inicio), "-i", self.caminho,
                                      "-an", "-vf", filtro, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                     stdout=subprocess.PIPE)

    def proximo(self):
        n = self.W * self.H * 3
        dados = self.proc.stdout.read(n)
        if len(dados) < n:
            self._abrir()
            dados = self.proc.stdout.read(n)
        return Image.frombytes("RGB", (self.W, self.H), dados)

    def fechar(self):
        if self.proc:
            self.proc.kill()


def fundo_videos(c, fmt, t, dur, estado):
    """Fundo com clipes reais: troca de clipe a cada pedaço da cena, com leve flash no corte."""
    W, H = FORMATOS[fmt][:2]
    clipes = c["videos"]
    n = len(clipes)
    idx = min(n - 1, int(t / (dur / n)))
    if estado.get("idx") != idx:
        if estado.get("clipe"):
            estado["clipe"].fechar()
        item = clipes[idx]
        cam, ini = (item, 0.0) if isinstance(item, str) else (item["arquivo"], float(item.get("inicio", 0)))
        estado["clipe"] = ClipeVideo(cam, W, H, ini, float(c.get("camera_lenta", 1.0)))
        estado["idx"] = idx
    frame = estado["clipe"].proximo().convert("RGBA")
    t_loc = t - idx * dur / n
    if t_loc < 0.15 and idx > 0:
        frame.alpha_composite(Image.new("RGBA", frame.size, (255, 255, 255, int(110 * (1 - t_loc / 0.15)))))
    frame.alpha_composite(sombra_foto(fmt))
    return frame


def renderizar(roteiro, fmt, cenas_info, audio, saida_mp4, capa, rascunho, legendas_on):
    W, H, topo, base = FORMATOS[fmt]
    if rascunho:
        W, H = W // 2, H // 2
    marca = roteiro["marca"]
    canvas_base = fundo_base(*FORMATOS[fmt][:2])
    total = sum(c["_dur"] for c in cenas_info)
    vertical = FORMATOS[fmt][1] > FORMATOS[fmt][0]
    u = FORMATOS[fmt][0] / 1080 if vertical else FORMATOS[fmt][1] / 1080
    # marca d'água discreta no alto
    fm = fonte("semibold", int(26 * u))
    # Marca d'água no alto: desligada por padrão (pedido da Dra.). Só aparece com "selo" no roteiro.
    selo = texto_dourado(marca["selo"].upper(), fm, 2, 2) if marca.get("selo") else None
    selo_y = int((topo - 90 * u) if vertical else 34 * u)
    # Logo no alto (regra da Dra.): logo + "DIREITO IMOBILIÁRIO" embaixo, em todas as cenas menos o card final
    # (que já tem a logo grande). Desligue com "logo_topo": false na marca.
    cabecalho = None
    if marca.get("logo") and marca.get("logo_topo", True):
        lg = carregar_logo(marca["logo"], largura=int((380 if vertical else 250) * u))
        esp = marca.get("especialidade", "Direito Imobiliário").upper()
        tx = texto_dourado(" ".join(esp), fonte("semibold", int((26 if vertical else 18) * u)))
        gap = int(10 * u)
        cabecalho = Image.new("RGBA", (max(lg.width, tx.width), lg.height + gap + tx.height), (0, 0, 0, 0))
        cabecalho.alpha_composite(lg, ((cabecalho.width - lg.width) // 2, 0))
        cabecalho.alpha_composite(tx, ((cabecalho.width - tx.width) // 2, lg.height + gap))
        Wf, Hf = FORMATOS[fmt][:2]
        alt = int(cabecalho.height * 2.0 + 40 * u)
        grad = np.zeros((Hf, Wf, 4), dtype=np.uint8)
        a = (np.clip(1 - np.arange(alt) / alt, 0, 1) ** 1.4 * 200).astype(np.uint8)
        grad[:alt, :, 3] = a[:, None]
        sombra_topo = Image.fromarray(grad, "RGBA")
        if vertical:
            cab_xy = ((FORMATOS[fmt][0] - cabecalho.width) // 2, int(28 * u))
        else:
            cab_xy = (int(50 * u), int(40 * u))

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if audio:
        cmd += ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast" if rascunho else "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", saida_mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    t_global = 0.0
    capa_salva = False
    for c in cenas_info:
        dur = c["_dur"]
        els = montar_cena(c, fmt, marca)
        fundo_img = preparar_imagem(c["imagem"], *FORMATOS[fmt][:2]) if c.get("imagem") else None
        legs = legendas_da_cena(c) if legendas_on else []
        ilus = c.get("ilustracao") or []
        if isinstance(ilus, str):
            ilus = [ilus]
        ilus_px, ilus_c, _ = layout_ilustracao(fmt, c.get("tipo"))
        leg_cache = {}
        estado_video = {}
        n_frames = int(round(dur * FPS))
        for i in range(n_frames):
            t = i / FPS
            if c.get("videos"):
                frame = fundo_videos(c, fmt, t, dur, estado_video)
            elif c.get("fotos") or c.get("antes"):
                frame = fundo_fotos(c, fmt, t, dur)
            else:
                bg = fundo_quadro(fundo_img, *FORMATOS[fmt][:2], t, dur) or canvas_base
                frame = bg.convert("RGBA")
            if selo is not None:
                frame.alpha_composite(selo, ((frame.width - selo.width) // 2, selo_y))
            if ilus:
                idx = min(len(ilus) - 1, int(t / (dur / len(ilus))))
                t_loc = t - idx * dur / len(ilus)
                im = ilustracoes.desenhar(ilus[idx], ilus_px, t_loc, c.get("ilustracao_opcoes", {}))
                frame.alpha_composite(im, (int(ilus_c[0] - ilus_px / 2), int(ilus_c[1] - ilus_px / 2)))
            if cabecalho is not None and c.get("tipo") != "cta":
                if c.get("fotos") or c.get("antes") or c.get("videos"):
                    frame.alpha_composite(sombra_topo)  # escurece o alto para a logo aparecer sobre a foto
                frame.alpha_composite(cabecalho, cab_xy)
            for e in els:
                e.desenhar(frame, t)
            # capa limpa: headline + desenho, sem legenda nem barra de progresso
            if c.get("tipo") == "gancho" and not capa_salva and t >= 1.4:
                frame.convert("RGB").save(capa, quality=92)
                capa_salva = True
            for (a, b, txt) in legs:
                if a <= t < b:
                    if txt not in leg_cache:
                        leg_cache[txt] = legenda_img(txt, fmt)
                    li, lx, ly = leg_cache[txt]
                    frame.alpha_composite(li, (lx, ly))
            # barra de progresso dourada fina
            d = ImageDraw.Draw(frame)
            prog = (t_global + t) / total
            yb = frame.height - int(10 * u)
            d.rectangle([0, yb, int(frame.width * prog), frame.height], fill=DOURADO + (255,))
            out = frame.convert("RGB")
            if rascunho:
                out = out.resize((W, H), Image.BILINEAR)
            proc.stdin.write(out.tobytes())
        if estado_video.get("clipe"):
            estado_video["clipe"].fechar()
        t_global += dur
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg falhou ao gerar o vídeo")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roteiro")
    ap.add_argument("--saida", required=True)
    ap.add_argument("--formatos", help="ex.: 9x16,16x9 (padrão: o que está no roteiro)")
    ap.add_argument("--sem-voz", action="store_true", help="não gerar locução automática")
    ap.add_argument("--sem-legenda", action="store_true")
    ap.add_argument("--rascunho", action="store_true", help="metade da resolução, mais rápido")
    a = ap.parse_args()

    with open(a.roteiro, encoding="utf-8") as fh:
        roteiro = json.load(fh)
    base_dir = os.path.dirname(os.path.abspath(a.roteiro))
    os.makedirs(a.saida, exist_ok=True)
    formatos = (a.formatos or ",".join(roteiro.get("formatos", ["9x16"]))).split(",")
    for f in formatos:
        if f not in FORMATOS:
            sys.exit(f"formato inválido: {f} (use {', '.join(FORMATOS)})")
    nome = slug(roteiro.get("titulo", "anuncio"))
    tmp = tempfile.mkdtemp(prefix="anuncio_")

    padrao = os.path.join(AQUI, "..", "assets", "logo-fernanda-cordeiro.jpg")
    if "logo" not in roteiro["marca"] and os.path.exists(padrao):
        roteiro["marca"]["logo"] = padrao
    logo = roteiro["marca"].get("logo")
    if logo and not os.path.isabs(logo):
        roteiro["marca"]["logo"] = os.path.join(base_dir, logo)
    cenas = roteiro["cenas"]
    abs_ = lambda x: x if os.path.isabs(x) else os.path.join(base_dir, x)
    for n, c in enumerate(cenas):
        for k in ("imagem", "antes", "depois"):
            if c.get(k):
                c[k] = abs_(c[k])
        if c.get("videos"):
            c["videos"] = [abs_(v) if isinstance(v, str) else {**v, "arquivo": abs_(v["arquivo"])} for v in c["videos"]]
        if c.get("fotos"):
            c["fotos"] = [abs_(f) for f in c["fotos"]]
            c["_modo0"] = n

    # 1) Locução: arquivo pronto (voz da própria advogada) > voz automática > sem voz
    voz_cfg = roteiro.get("voz", {})
    audio_pronto = voz_cfg.get("arquivo")
    trechos = []
    usou_voz = False
    if audio_pronto:
        audio_pronto = audio_pronto if os.path.isabs(audio_pronto) else os.path.join(base_dir, audio_pronto)
        partes = dividir_gravacao(audio_pronto, cenas, tmp)
        t = 0.0
        for c, arq in zip(cenas, partes):
            c["_fala_dur"] = duracao_audio(arq)
            c["_fala_ini"] = 0.15
            c["_dur"] = max(float(c.get("duracao", 2.5)), c["_fala_dur"] + 0.45)
            trechos.append((t + 0.15, arq))
            t += c["_dur"]
        usou_voz = True
    else:
        falhou = False
        for n, c in enumerate(cenas):
            dur_min = float(c.get("duracao", 3))
            c["_dur"] = dur_min
            if a.sem_voz or falhou or not c.get("fala") or voz_cfg.get("ativa") is False:
                continue
            arq = os.path.join(tmp, f"voz{n}.mp3")
            if gerar_voz(c["fala"], voz_cfg.get("nome", "pt-BR-FranciscaNeural"),
                         voz_cfg.get("velocidade", "+8%"), arq):
                arq = arq.replace(".mp3", ".wav")
                c["_voz"] = arq
                c["_fala_dur"] = duracao_audio(arq)
                c["_fala_ini"] = 0.15
                c["_dur"] = max(dur_min, c["_fala_dur"] + 0.45)
                usou_voz = True
            else:
                falhou = True
                print("AVISO: locução automática indisponível (sem internet ou edge-tts ausente). "
                      "O vídeo sai sem voz, só com legendas.", file=sys.stderr)
        t = 0.0
        for c in cenas:
            if c.get("_voz"):
                trechos.append((t + 0.15, c["_voz"]))
            t += c["_dur"]
    total = sum(c["_dur"] for c in cenas)

    musica = roteiro.get("musica")
    if musica and not os.path.isabs(musica):
        musica = os.path.join(base_dir, musica)
    audio = montar_audio(trechos, total, musica, os.path.join(tmp, "trilha.m4a"), tmp) \
        if (trechos or musica) else None

    # 2) Legenda .srt (para subir junto no YouTube/Meta)
    srt = []
    t0 = 0.0
    for c in cenas:
        for a_, b_, txt in legendas_da_cena(c):
            srt.append(f"{len(srt) + 1}\n{srt_tempo(t0 + a_)} --> {srt_tempo(t0 + b_)}\n{txt}\n")
        t0 += c["_dur"]
    with open(os.path.join(a.saida, f"{nome}.srt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(srt))

    # 3) Vídeos
    for fmt in formatos:
        mp4 = os.path.join(a.saida, f"{nome}_{fmt}.mp4")
        capa = os.path.join(a.saida, f"capa_{nome}_{fmt}.jpg")
        renderizar(roteiro, fmt, cenas, audio, mp4, capa, a.rascunho, not a.sem_legenda)
        print(f"OK {mp4}  ({total:.1f} s, {'com' if usou_voz else 'sem'} voz)")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
