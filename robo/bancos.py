"""Leiloeiros de imóveis de bancos (Itaú, Santander, Inter, Bradesco...) que abrem sem bloqueio:
Frazão Leilões e Biasi Leilões. Devolve itens no mesmo formato do leiloeiros.py.

Só entram lotes ABERTOS para lance e nas cidades/UF dos clientes (o filtro final é no leiloeiros.py).
"""
from __future__ import annotations

import html
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import garimpo as g  # noqa: E402

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def baixar(url: str, ajax: bool = False) -> str:
    h = {"User-Agent": UA}
    if ajax:
        h["X-Requested-With"] = "XMLHttpRequest"
    for tent in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            time.sleep(3 * (tent + 1))
    return ""


def texto(s: str) -> str:
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def tipo_de(t: str) -> str | None:
    s = g.norm(t)
    if re.match(r"(terreno|lote\b|fazenda|sala|loja|galpao|predio|imovel comercial|area)", s):
        return None
    if re.search(r"apartamento|\bapto\b|cobertura|flat|unidade residencial", s):
        return "Apartamento"
    if re.search(r"\bcasa|sobrado|residencia", s):
        return "Casa"
    return None


def futuro(pracas) -> bool:
    """Fica só o que ainda tem praça hoje ou depois (a data que já passou não serve ao cliente)."""
    import datetime as dt
    hoje = dt.date.today()
    for _, d, _ in pracas:
        m = re.match(r"(\d\d)/(\d\d)/(\d{4})", d or "")
        if m and dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) >= hoje:
            return True
    return False


def _item(fonte, chave, uf, cidade, bairro, titulo, endereco, tipo, pracas, area, foto, link, vendedor, modalidade):
    precos = [v for _, _, v in pracas if v]
    return {
        "chave": chave, "uf": uf, "fonte": fonte, "vendedor": vendedor, "tipo": tipo,
        "cidade": cidade, "bairro": bairro, "titulo": titulo, "endereco": endereco,
        "modalidade": modalidade, "preco": min(precos) if precos else None,
        "data_leilao": "; ".join(f"{r}: {d}" for r, d, _ in pracas if d) or None,
        "area": area, "area_maior": None, "quartos": None, "vagas": None,
        "regra_condominio": "condomínio: conferir no edital" if re.search(r"condom", g.norm(titulo)) else "",
        "gravame": False, "ocupado": False if "DESOCUPAD" in titulo.upper() else None,
        "descricao": "", "foto": foto, "link": link, "link_caixa": None, "id_caixa": None, "comparaveis": [],
    }


# ------------------------------------------------------------------- Frazão
def frazao(ufs: set[str]) -> list[dict]:
    base = "https://www.frazaoleiloes.com.br"
    ids = set()
    for p in ("", "itau/leiloes", "santander/leiloes", "banco-inter/leiloes", "judicial/leiloes"):
        ids.update(re.findall(r'href="/leilao/(\d+)', baixar(f"{base}/{p}")))
    out = []
    for lid in sorted(ids):
        for uf in sorted(ufs):
            s = baixar(f"{base}/Sale/SearchLotResult?bid={lid}&categoria=&uf={uf}&cidade=&bairro=&tipoimovel="
                       f"&subtipoImovel=&area=&preco=&term=&start=0&limit=200&page=0&vendaDireta=false&FilterByNumber=true",
                       ajax=True)
            for c in s.split('id="card-lote"')[1:]:
                t = texto(c)
                if "LIBERADO PARA LANCE" not in t:
                    continue
                tit = re.search(r'<b title="([^"]+)"', c)
                link = re.search(r'href="(/lote/[^"]+)"', c)
                if not tit or not link:
                    continue
                titulo = html.unescape(tit.group(1)).strip()
                tipo = tipo_de(titulo)
                m = re.search(r"\b(?:em|no|na|nos|nas)\s+(.+?),\s*(.+?)\s+(PR|SC)\s*$", titulo)
                if not tipo or not m:
                    continue
                pracas = [((f"{n}º " if n else "") + "Leilão", d.replace("h", ":"), g.num_br(v)) for n, d, v in
                          re.findall(r"(?:(\d)º )?Leilão: (\d\d/\d\d/\d{4} às \d\dh\d\d) R\$ ([\d.,]+)", t)]
                if not futuro(pracas):
                    continue
                area = re.search(r"([\d.]+(?:,\d+)?) m²", t)
                end = re.search(re.escape(titulo) + r"\s+(.+?)\s+(?:[\d.]+(?:,\d+)? m²|\dº Leilão)", t)
                banco = re.search(r'alt="Logo ([^"]+)"', c)
                vend = (banco.group(1).strip() if banco else "")
                judicial = bool(re.search(r"vara|judicial|tribunal|justi", g.norm(vend)))
                foto = re.search(r'<img loading="lazy" src="([^"]+)"', c)
                out.append(_item("Frazão Leilões", "frazao-" + link.group(1).split("/")[-1].split("-")[0], uf,
                                 m.group(2).strip(), m.group(1).strip(), titulo, end.group(1) if end else "", tipo,
                                 pracas, g.num_br(area.group(1)) if area else None, foto.group(1) if foto else None,
                                 base + link.group(1), "Frazão Leilões" + (f" · {vend}" if vend else ""),
                                 "Leilão Judicial" if judicial else "Leilão Extrajudicial (banco)"))
            time.sleep(1)
    return out


# ------------------------------------------------------------------- Biasi
def biasi(ufs: set[str]) -> list[dict]:
    base = "https://www.biasileiloes.com.br"
    ids = set()
    for p in ("", "leiloes/biasileiloes", "leiloes/itau", "leiloes/santander", "leiloes/banco-rodobens",
              "leiloes/Creditas", "leiloes/sicoob-unimais", "leiloes/rodobens-consorcio"):
        ids.update(re.findall(r'href="/leilao/(\d+)', baixar(f"{base}/{p}")))
    out = []
    for lid in sorted(ids):
        s = baixar(f"{base}/leilao/{lid}/x")
        if not s:
            continue
        cab = texto(s.split('href="/lotes/', 1)[0])
        datas = re.findall(r"(\d)[ªº] (?:Data|Praça)[: -]+(\d\d/\d\d/\d{4})", cab)
        hora = re.search(r"(\d\d:\d\d)", cab[cab.find(datas[0][1]):] if datas else "")
        dmap = {n: f"{d} às {hora.group(1) if hora else ''}".strip() for n, d in datas}
        cards = re.split(r'(?=<a[^>]+href="/lotes/\d+/)', s)
        vistos = set()
        for c in cards:
            link = re.match(r'<a[^>]+href="(/lotes/(\d+)/[^"]+)"', c)
            if not link or link.group(2) in vistos:
                continue
            t = texto(c[:6000])
            m = re.search(r"((?:Casa|Apartamento|Sobrado|Cobertura)[^|]*?) - ([^-]+?) - ([^-/]+)/(PR|SC)\b", t)
            if not m or m.group(4) not in ufs:
                continue
            if re.search(r"vendido|encerrado|retirado|suspenso", g.norm(t[:400])):
                continue
            vistos.add(link.group(2))
            titulo = f"{m.group(1).strip()} - {m.group(2).strip()} - {m.group(3).strip()}/{m.group(4)}"
            tipo = tipo_de(titulo)
            if not tipo:
                continue
            pracas = [(f"{n}º Leilão", dmap.get(n), g.num_br(v)) for n, v in
                      re.findall(r"(\d)º Leilão: R\$ ([\d.,]+)", t)]
            if not futuro(pracas):
                continue
            foto = re.search(r'<img[^>]+src="([^"]+)"', c)
            area = re.search(r"([\d.]+(?:,\d+)?) ?m²", t)
            out.append(_item("Biasi Leilões", "biasi-" + link.group(2), m.group(4), m.group(3).strip(),
                             m.group(2).strip(), titulo, "", tipo, pracas,
                             g.num_br(area.group(1)) if area else None, foto.group(1) if foto else None,
                             base + link.group(1), "Biasi Leilões", "Leilão Extrajudicial (banco)"))
        time.sleep(1)
    return out


if __name__ == "__main__":
    import json
    r = frazao({"PR", "SC"}) + biasi({"PR", "SC"})
    print(json.dumps([{k: i[k] for k in ("fonte", "tipo", "cidade", "bairro", "preco", "data_leilao", "area")}
                      for i in r], ensure_ascii=False, indent=1))
