"""Biblioteca de ilustrações animadas (desenho próprio, sem direito autoral de terceiros).

Cada ilustração é desenhada em coordenadas 0–100 e animada pelo tempo t (segundos desde que
apareceu). Estilo: traço dourado sobre preenchimento grafite, com detalhes em dourado claro.

Uso: img = desenhar("casa_travada", 560, t, opcoes)  -> Image RGBA 560x560
Nomes disponíveis: ver ILUSTRACOES no fim do arquivo.
"""
import math

from PIL import Image, ImageDraw, ImageFont
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
FONTE = os.path.join(AQUI, "..", "assets", "fonts", "Poppins-ExtraBold.ttf")

OURO = (212, 172, 84, 255)
OURO_CLARO = (247, 226, 160, 255)
OURO_ESC = (120, 90, 34, 255)
GRAF = (52, 52, 56, 255)
GRAF_CLARO = (78, 78, 84, 255)
CINZA = (190, 190, 190, 255)
PAPEL = (238, 232, 218, 255)
SS = 2  # supersampling


def back_out(x):
    x = max(0.0, min(1.0, x))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


class Tela:
    """ImageDraw em coordenadas 0–100."""

    def __init__(self, px):
        self.N = px * SS
        self.img = Image.new("RGBA", (self.N, self.N), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self.k = self.N / 100

    def p(self, x, y):
        return (x * self.k, y * self.k)

    def w(self, v):
        return max(1, int(v * self.k))

    def ret(self, x1, y1, x2, y2, fill=GRAF, out=OURO, lw=1.6, r=1.5):
        self.d.rounded_rectangle([*self.p(x1, y1), *self.p(x2, y2)], radius=self.w(r),
                                 fill=fill, outline=out, width=self.w(lw) if out else 0)

    def poli(self, pts, fill=GRAF, out=OURO, lw=1.6):
        pts = [self.p(x, y) for x, y in pts]
        self.d.polygon(pts, fill=fill)
        if out:
            self.d.line(pts + [pts[0]], fill=out, width=self.w(lw), joint="curve")

    def circ(self, x, y, r, fill=GRAF, out=OURO, lw=1.6):
        self.d.ellipse([*self.p(x - r, y - r), *self.p(x + r, y + r)], fill=fill,
                       outline=out, width=self.w(lw) if out else 0)

    def linha(self, pts, cor=OURO, lw=1.6):
        self.d.line([self.p(x, y) for x, y in pts], fill=cor, width=self.w(lw), joint="curve")

    def arco(self, x, y, r, a0, a1, cor=OURO, lw=1.6):
        self.d.arc([*self.p(x - r, y - r), *self.p(x + r, y + r)], a0, a1, fill=cor, width=self.w(lw))

    def texto(self, x, y, txt, tam, cor=OURO_CLARO):
        f = ImageFont.truetype(FONTE, int(tam * self.k))
        l, t, r, b = f.getbbox(txt)
        self.d.text((x * self.k - (r - l) / 2 - l, y * self.k - (b - t) / 2 - t), txt, font=f, fill=cor)

    def colar(self, outra, cx, cy, ang=0, esc=1.0):
        im = outra.img
        if esc != 1.0:
            im = im.resize((max(1, int(im.width * esc)), max(1, int(im.height * esc))), Image.LANCZOS)
        if ang:
            im = im.rotate(ang, resample=Image.BICUBIC, expand=True)
        x, y = self.p(cx, cy)
        self.img.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))


def brilhos(c, t, pts):
    for i, (x, y) in enumerate(pts):
        a = (math.sin(t * 4 + i * 1.7) + 1) / 2
        r = 1.0 + 1.6 * a
        cor = (247, 226, 160, int(80 + 175 * a))
        c.linha([(x - r, y), (x + r, y)], cor, 0.8)
        c.linha([(x, y - r), (x, y + r)], cor, 0.8)


# ---------------------------------------------------------------- peças
def _casa(c, t, cx=50, base=86, esc=1.0):
    s = esc
    X = lambda v: cx + (v - 50) * s
    Y = lambda v: base - (86 - v) * s
    c.ret(X(24), Y(46), X(76), Y(86))
    c.ret(X(64), Y(20), X(72), Y(38), r=0.5)  # chaminé
    c.poli([(X(16), Y(49)), (X(50), Y(18)), (X(84), Y(49))], fill=OURO_ESC)
    luz = int(150 + 105 * (math.sin(t * 3) + 1) / 2)
    janela = (247, 226, 160, luz)
    c.ret(X(30), Y(55), X(41), Y(66), fill=janela, lw=1.2, r=0.6)
    c.ret(X(59), Y(55), X(70), Y(66), fill=janela, lw=1.2, r=0.6)
    c.ret(X(45), Y(64), X(55), Y(86), fill=GRAF_CLARO, lw=1.2, r=0.6)
    c.circ(X(53), Y(76), 0.8 * s, fill=OURO, out=None)
    # fumaça
    for i in range(3):
        fase = (t * 0.6 + i / 3) % 1
        c.circ(X(68) + math.sin(fase * 6) * 2, Y(17) - fase * 14 * s, (1.2 + fase * 2.4) * s,
               fill=(190, 190, 190, int(140 * (1 - fase))), out=None)


def _pessoa(c, x, y, s=1.0, cor=GRAF, t=0.0, fase=0.0):
    dy = math.sin(t * 3 + fase) * 1.2
    c.ret(x - 9 * s, y - 2 * s + dy, x + 9 * s, y + 24 * s + dy, fill=cor, r=8 * s)
    c.circ(x, y - 10 * s + dy, 7 * s, fill=PAPEL, out=OURO)


def _cadeado(c, frac=0.34):
    k = Tela(int(c.N / SS * frac))
    k.arco(50, 38, 16, 180, 360, OURO, 5)
    k.linha([(34, 38), (34, 48)], OURO, 5)
    k.linha([(66, 38), (66, 48)], OURO, 5)
    k.ret(26, 46, 74, 86, fill=OURO, out=OURO_ESC, lw=1.5, r=6)
    k.circ(50, 62, 5, fill=OURO_ESC, out=None)
    k.ret(48, 62, 52, 76, fill=OURO_ESC, out=None, r=1)
    return k


def _carimbo(c, txt, frac=0.36):
    k = Tela(int(c.N / SS * frac))
    k.circ(50, 50, 40, fill=(0, 0, 0, 0), out=OURO, lw=4)
    k.circ(50, 50, 33, fill=(0, 0, 0, 0), out=OURO, lw=1.5)
    k.texto(50, 50, txt, min(20, 84 / max(1, len(txt))), OURO)  # texto longo encolhe
    return k


# ---------------------------------------------------------------- ilustrações
def casa(c, t, o):
    _casa(c, t)
    brilhos(c, t, [(12, 30), (88, 26), (90, 70)])


def casa_travada(c, t, o):
    _casa(c, t)
    # correntes em X aparecem
    p = ease(t / 0.4)
    c.linha([(20, 48), (20 + 60 * p, 48 + 36 * p)], CINZA, 2.4)
    c.linha([(80, 48), (80 - 60 * p, 48 + 36 * p)], CINZA, 2.4)
    if t > 0.25:
        ang = math.sin(t * 7) * 18 * math.exp(-(t - 0.25) * 1.2)
        esc = back_out((t - 0.25) / 0.35)
        c.colar(_cadeado(c), 50, 70, ang, max(0.01, esc))


def casa_presente(c, t, o):
    _casa(c, t)
    c.ret(47, 46, 53, 86, fill=OURO_CLARO, out=None, r=0)
    p = back_out(t / 0.5)
    c.poli([(50, 22), (50 - 12 * p, 14), (50 - 12 * p, 28)], fill=OURO_CLARO, out=OURO, lw=1)
    c.poli([(50, 22), (50 + 12 * p, 14), (50 + 12 * p, 28)], fill=OURO_CLARO, out=OURO, lw=1)
    c.circ(50, 22, 3, fill=OURO, out=None)
    # coraçõezinhos subindo
    for i in range(3):
        fase = (t * 0.5 + i / 3) % 1
        x, y = 20 + i * 30, 40 - fase * 30
        a = int(255 * math.sin(fase * math.pi))
        c.circ(x, y, 2.2, fill=(247, 226, 160, a), out=None)


def familia(c, t, o):
    _pessoa(c, 30, 48, 1.15, GRAF, t, 0)
    _pessoa(c, 70, 48, 1.15, GRAF, t, 1.3)
    _pessoa(c, 50, 64, 0.8, OURO_ESC, t, 2.4)
    c.linha([(10, 92), (90, 92)], OURO, 1.2)
    brilhos(c, t, [(50, 20), (16, 28), (86, 30)])


def conflito(c, t, o):
    _pessoa(c, 24, 50, 1.1, GRAF, t, 0)
    _pessoa(c, 76, 50, 1.1, GRAF, t, 2)
    pisca = int(t * 6) % 2 == 0
    cor = OURO_CLARO if pisca else OURO
    c.poli([(52, 28), (42, 52), (50, 52), (44, 74), (60, 46), (51, 46), (58, 28)], fill=cor, out=OURO_ESC, lw=1)
    for x in (14, 86):
        c.texto(x, 22 + math.sin(t * 5 + x) * 2, "!", 14, OURO_CLARO)


def documento(c, t, o):
    c.poli([(26, 10), (64, 10), (76, 22), (76, 90), (26, 90)], fill=PAPEL, out=OURO, lw=1.4)
    c.poli([(64, 10), (64, 22), (76, 22)], fill=(210, 200, 180, 255), out=OURO, lw=1)
    n = min(7, int(t * 6) + 1)
    for i in range(n):
        larg = 40 if i % 3 else 30
        c.linha([(33, 30 + i * 8), (33 + larg * min(1, t * 6 - i if i == n - 1 else 1), 30 + i * 8)],
                (120, 120, 120, 255), 1.6)
    titulo = o.get("texto")
    if titulo:
        c.texto(45, 21, titulo, 5.5, OURO_ESC)
    if t > 1.0:
        e = 1.8 - 0.8 * ease((t - 1.0) / 0.25)
        c.colar(_carimbo(c, o.get("carimbo", "OK")), 62, 72, -14, e)


def cartorio(c, t, o):
    c.poli([(12, 36), (50, 12), (88, 36)], fill=OURO_ESC)
    c.ret(14, 36, 86, 42, fill=OURO, out=OURO_ESC, lw=1, r=0)
    for i in range(5):
        x = 20 + i * 15
        h = 38 * ease((t - i * 0.08) / 0.4)
        c.ret(x - 3.5, 80 - h, x + 3.5, 80, fill=GRAF_CLARO, lw=1.2, r=0.5)
    c.ret(10, 80, 90, 86, fill=OURO_ESC, r=0)
    c.ret(6, 86, 94, 92, fill=OURO, out=OURO_ESC, lw=1, r=0)
    c.texto(50, 30, o.get("texto", "CARTÓRIO"), 5.5, OURO_CLARO)


def aliquota(c, t, o):
    de, ate = o.get("de", "4%"), o.get("ate", "8%")
    c.linha([(14, 84), (88, 84)], CINZA, 1.4)
    h1 = 26 * ease(t / 0.5)
    h2 = 52 * ease((t - 0.5) / 0.9)
    c.ret(22, 84 - h1, 44, 84, fill=GRAF_CLARO, r=1)
    c.ret(56, 84 - h2, 78, 84, fill=OURO, out=OURO_CLARO, r=1)
    c.texto(33, 84 - h1 - 7, de, 9, CINZA)
    if h2 > 4:
        c.texto(67, 84 - h2 - 7, ate, 11, OURO_CLARO)
    c.texto(33, 91, o.get("rotulo_de", "HOJE"), 5, CINZA)
    c.texto(67, 91, o.get("rotulo_ate", "TETO"), 5, OURO_CLARO)
    if t > 1.2:
        a = int(255 * ease((t - 1.2) / 0.3))
        c.linha([(40, 50), (52, 32)], (247, 226, 160, a), 2)
        c.poli([(52, 32), (46, 33), (51, 38)], fill=(247, 226, 160, a), out=None)


def ampulheta(c, t, o):
    k = Tela(c.N // SS)
    k.ret(26, 8, 74, 14, fill=OURO, out=OURO_ESC, lw=1, r=1)
    k.ret(26, 86, 74, 92, fill=OURO, out=OURO_ESC, lw=1, r=1)
    k.poli([(32, 14), (68, 14), (52, 50), (68, 86), (32, 86), (48, 50)], fill=(60, 60, 64, 180), out=OURO, lw=1.4)
    f = (t / 3.0) % 1
    topo = 1 - f
    y = 50 - 32 * topo
    k.poli([(50 - 16 * topo, y), (50 + 16 * topo, y), (51, 49), (49, 49)], fill=OURO_CLARO, out=None)
    yb = 86 - 22 * f
    k.poli([(34, 86), (66, 86), (50 + 14 * (1 - f) * 0.6, yb), (50 - 14 * (1 - f) * 0.6, yb)], fill=OURO_CLARO, out=None)
    for i in range(4):
        yy = 52 + ((t * 40 + i * 8) % 30)
        if yy < yb:
            k.circ(50, yy, 0.8, fill=OURO_CLARO, out=None)
    c.colar(k, 50, 50)


def calendario(c, t, o):
    meses = o.get("meses", ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN"])
    c.ret(18, 18, 82, 88, fill=PAPEL, out=OURO, lw=1.4, r=3)
    c.ret(18, 18, 82, 36, fill=OURO, out=OURO, lw=1.4, r=3)
    for x in (32, 68):
        c.ret(x - 2, 12, x + 2, 24, fill=OURO_ESC, out=None, r=1)
    i = min(len(meses) - 1, int(t / 0.45))
    c.texto(50, 27, meses[i], 9, (40, 40, 40, 255))
    for r_ in range(4):
        for col in range(5):
            x, y = 26 + col * 12, 46 + r_ * 10
            marcado = (r_ * 5 + col) < (t * 10) % 20
            c.ret(x - 3.5, y - 3, x + 3.5, y + 3, fill=OURO if marcado else (210, 204, 190, 255), out=None, r=1)
    if o.get("ano"):
        c.texto(50, 95, o["ano"], 6, OURO_CLARO)


def grafico_alta(c, t, o):
    c.linha([(14, 14), (14, 86), (90, 86)], CINZA, 1.4)
    pts = [(16, 78), (30, 70), (42, 72), (56, 56), (68, 50), (84, 26)]
    p = ease(t / 1.2) * (len(pts) - 1)
    n = int(p)
    traco = pts[:n + 1]
    if n < len(pts) - 1:
        a, b = pts[n], pts[n + 1]
        f = p - n
        traco.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    if len(traco) > 1:
        c.linha(traco, OURO_CLARO, 2.6)
    x, y = traco[-1]
    c.circ(x, y, 2.4, fill=OURO, out=OURO_CLARO, lw=1)
    if p >= len(pts) - 1.01:
        c.poli([(84, 18), (78, 28), (89, 30)], fill=OURO_CLARO, out=None)
    k = Tela(int(c.N / SS * 0.34))
    _casa(k, t)
    c.colar(k, 32, 36)
    if o.get("texto"):
        c.texto(60, 94, o["texto"], 5, CINZA)


def balanca(c, t, o):
    ang = math.sin(t * 2.2) * 8
    c.ret(48, 22, 52, 84, fill=OURO, out=OURO_ESC, lw=1, r=1)
    c.ret(34, 84, 66, 90, fill=OURO, out=OURO_ESC, lw=1, r=2)
    c.circ(50, 20, 3.5, fill=OURO_CLARO, out=OURO_ESC, lw=1)
    r = math.radians(ang)
    lx, ly = 50 - 32 * math.cos(r), 26 - 32 * math.sin(r)
    rx, ry = 50 + 32 * math.cos(r), 26 + 32 * math.sin(r)
    c.linha([(lx, ly), (rx, ry)], OURO, 2.2)
    for x, y in ((lx, ly), (rx, ry)):
        c.linha([(x, y), (x - 10, y + 22)], CINZA, 0.8)
        c.linha([(x, y), (x + 10, y + 22)], CINZA, 0.8)
        c.d.chord([*c.p(x - 12, y + 16), *c.p(x + 12, y + 28)], 0, 180, fill=OURO_ESC, outline=OURO, width=c.w(1.2))


def conversa(c, t, o):
    c.ret(28, 6, 72, 94, fill=GRAF, out=OURO, lw=1.8, r=7)
    c.ret(32, 14, 68, 84, fill=(30, 30, 32, 255), out=None, r=2)
    c.ret(44, 88, 56, 90, fill=OURO, out=None, r=1)
    bolhas = [(35, 20, 58, 30, GRAF_CLARO), (42, 34, 65, 44, OURO_ESC), (35, 48, 60, 58, GRAF_CLARO)]
    for i, (x1, y1, x2, y2, cor) in enumerate(bolhas):
        p = back_out((t - 0.15 - i * 0.45) / 0.3)
        if p <= 0:
            continue
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        w, h = (x2 - x1) / 2 * p, (y2 - y1) / 2 * p
        c.ret(cx - w, cy - h, cx + w, cy + h, fill=cor, out=None, r=3)
        if p > 0.9:
            c.linha([(cx - w + 3, cy - 1.5), (cx + w - 5, cy - 1.5)], CINZA, 0.9)
            c.linha([(cx - w + 3, cy + 1.8), (cx + w - 9, cy + 1.8)], CINZA, 0.9)
    for i in range(3):
        a = (math.sin(t * 6 - i) + 1) / 2
        c.circ(44 + i * 6, 72, 1.6, fill=(247, 226, 160, int(90 + 165 * a)), out=None)


def lupa(c, t, o):
    documento(c, 99, {"texto": o.get("texto")})
    x = 50 + math.sin(t * 1.8) * 14
    y = 48 + math.cos(t * 1.3) * 12
    c.circ(x, y, 13, fill=(247, 226, 160, 60), out=OURO, lw=2.6)
    a = math.radians(45)
    c.linha([(x + 13 * math.cos(a), y + 13 * math.sin(a)), (x + 26 * math.cos(a), y + 26 * math.sin(a))], OURO, 4.5)


# ---------------------------------------------------------------- história de imóvel (leilão e reforma)
def _casa_velha(c, t):
    c.ret(24, 46, 76, 86, fill=(70, 66, 60, 255), out=(130, 120, 100, 255))
    c.poli([(16, 49), (50, 18), (84, 49)], fill=(60, 56, 50, 255), out=(130, 120, 100, 255))
    c.poli([(50, 18), (58, 25), (54, 27)], fill=(36, 34, 32, 255), out=None)  # telha faltando
    for x in (30, 59):  # janelas quebradas
        c.ret(x, 55, x + 11, 66, fill=(30, 30, 30, 255), out=(130, 120, 100, 255), lw=1.2, r=0.4)
        c.linha([(x + 1, 56), (x + 6, 61), (x + 3, 65)], (150, 150, 150, 255), 0.7)
        c.linha([(x + 6, 61), (x + 10, 58)], (150, 150, 150, 255), 0.7)
    c.ret(45, 64, 55, 86, fill=(60, 48, 36, 255), out=(130, 120, 100, 255), lw=1.2, r=0.4)
    c.linha([(44, 68), (56, 80)], (120, 100, 70, 255), 2.2)  # tábuas na porta
    c.linha([(56, 68), (44, 80)], (120, 100, 70, 255), 2.2)
    c.linha([(66, 48), (62, 56), (68, 63), (64, 72)], (40, 38, 36, 255), 0.8)  # rachadura
    c.linha([(27, 74), (31, 79), (28, 84)], (40, 38, 36, 255), 0.8)
    for i in range(9):  # mato balançando
        x = 18 + i * 8
        dx = math.sin(t * 3 + i) * 1.5
        c.linha([(x, 88), (x + dx - 2, 80 + (i % 3) * 2)], (96, 110, 60, 255), 1.0)
        c.linha([(x, 88), (x + dx + 2, 81 + (i % 2) * 3)], (96, 110, 60, 255), 1.0)
    c.linha([(10, 88), (90, 88)], (110, 100, 80, 255), 1.0)


def _casa_nova(c, t):
    _casa(c, t)
    for x in (20, 80):  # arbustos
        c.circ(x, 84, 6, fill=(70, 110, 60, 255), out=OURO, lw=0.8)
    c.linha([(10, 89), (90, 89)], OURO, 1.0)


def casa_velha(c, t, o):
    _casa_velha(c, t)


def casa_nova(c, t, o):
    _casa_nova(c, t)
    brilhos(c, t, [(12, 26), (88, 22), (92, 60), (8, 62)])


def casa_reforma(c, t, o):
    """Casa velha que se transforma na reformada (linha dourada varrendo)."""
    virada = o.get("virada", 1.0)
    k = max(0.0, min(1.0, (t - virada) / 0.9))
    k = k * k * (3 - 2 * k)
    velha, nova = Tela(c.N // SS), Tela(c.N // SS)
    _casa_velha(velha, t)
    _casa_nova(nova, t)
    c.img.alpha_composite(velha.img)
    if k > 0:
        wx = int(c.N * k)
        c.img.paste((0, 0, 0, 0), (0, 0, wx, c.N))
        c.img.paste(nova.img.crop((0, 0, wx, c.N)), (0, 0))
        if k < 1:
            c.d.rectangle([wx - c.w(0.6), c.w(8), wx + c.w(0.6), c.w(94)], fill=OURO_CLARO)
            brilhos(c, t * 2, [(wx / c.k, 20), (wx / c.k, 50), (wx / c.k, 80)])
    if k >= 1:
        brilhos(c, t, [(12, 26), (88, 22), (92, 60)])


def martelo(c, t, o):
    """Martelo de leilão batendo (bate duas vezes)."""
    c.ret(18, 80, 62, 88, fill=OURO_ESC, out=OURO, lw=1.2, r=1.5)  # base
    fase = t % 1.1
    ang = -35 + 35 * min(1, fase / 0.25) if fase < 0.25 else -35 * min(1, (fase - 0.25) / 0.6)
    ang = math.radians(ang)
    px, py = 78, 70  # pivô na ponta do cabo

    def rot(x, y):
        dx, dy = x - px, y - py
        return (px + dx * math.cos(ang) - dy * math.sin(ang), py + dx * math.sin(ang) + dy * math.cos(ang))
    cabo = [rot(x, y) for x, y in [(42, 67), (78, 67), (78, 72), (42, 72)]]
    cabeca = [rot(x, y) for x, y in [(26, 58), (46, 58), (46, 81), (26, 81)]]
    c.poli(cabo, fill=(120, 80, 40, 255), out=OURO, lw=1)
    c.poli(cabeca, fill=OURO, out=OURO_ESC, lw=1.2)
    if 0.2 < fase < 0.45:  # impacto
        a = int(255 * (1 - (fase - 0.2) / 0.25))
        for dx, dy in ((-14, -6), (-16, 2), (14, -6), (16, 2)):
            c.linha([(40 + dx * 0.6, 78 + dy * 0.6), (40 + dx, 78 + dy)], (247, 226, 160, a), 1.2)
    if o.get("texto"):
        c.texto(50, 20, o["texto"], 9, OURO_CLARO)


def placa_vendido(c, t, o):
    k = Tela(int(c.N / SS * 0.62))
    _casa_nova(k, t)
    c.colar(k, 36, 50)
    ang = math.sin(t * 2.5) * 4
    p = Tela(int(c.N / SS * 0.5))
    p.ret(48, 30, 52, 100, fill=(120, 80, 40, 255), out=OURO, lw=1)
    p.ret(10, 30, 90, 62, fill=OURO, out=OURO_ESC, lw=1.5, r=2)
    p.texto(50, 46, o.get("texto", "VENDIDO"), 13, (40, 30, 10, 255))
    esc = back_out(t / 0.4)
    c.colar(p, 72, 64, ang, max(0.01, esc))


def pessoa_cama(c, t, o):
    """Pessoa doente deitada na cama, com monitor cardíaco pulsando."""
    # monitor
    c.ret(58, 10, 92, 36, fill=GRAF, out=OURO, lw=1.4, r=2)
    pts = []
    for i in range(33):
        x = 61 + i
        fase = (i / 32 * 2 + t * 1.2) % 1.0
        y = 24
        if 0.40 < fase < 0.45:
            y = 14
        elif 0.45 < fase < 0.50:
            y = 31
        pts.append((x, y))
    c.linha(pts, OURO_CLARO, 1.1)
    c.linha([(75, 36), (75, 46)], CINZA, 1.0)
    # cama
    c.ret(8, 62, 92, 70, fill=OURO_ESC, out=OURO, lw=1.2, r=1)
    c.ret(8, 46, 13, 86, fill=GRAF_CLARO, out=OURO, lw=1.2, r=1)
    c.ret(87, 56, 92, 86, fill=GRAF_CLARO, out=OURO, lw=1.2, r=1)
    # travesseiro e pessoa
    c.ret(14, 52, 30, 62, fill=PAPEL, out=OURO, lw=1.0, r=3)
    resp = math.sin(t * 2.2) * 0.8
    c.circ(23, 50, 6.5, fill=PAPEL, out=OURO)
    c.ret(30, 52 - resp, 86, 63, fill=GRAF_CLARO, out=OURO, lw=1.2, r=4)  # cobertor
    # termômetro / cruz
    a = 0.5 + 0.5 * math.sin(t * 4)
    cor = (247, 226, 160, int(120 + 135 * a))
    c.ret(44, 14, 50, 32, fill=cor, out=OURO, lw=0.8, r=0.5)
    c.ret(38, 20, 56, 26, fill=cor, out=OURO, lw=0.8, r=0.5)


def escudo(c, t, o):
    """Escudo do seguro com check aparecendo."""
    k = ease(t / 0.5)
    c.poli([(50, 8), (84, 20), (80, 56), (50, 90), (20, 56), (16, 20)], fill=GRAF, out=OURO, lw=2)
    c.poli([(50, 16), (76, 25), (73, 54), (50, 81), (27, 54), (24, 25)], fill=OURO_ESC, out=OURO, lw=1)
    if t > 0.4:
        e = ease((t - 0.4) / 0.4)
        p1, p2, p3 = (35, 48), (46, 60), (67, 36)
        pts = [p1, (p1[0] + (p2[0] - p1[0]) * min(1, e * 2), p1[1] + (p2[1] - p1[1]) * min(1, e * 2))]
        if e > 0.5:
            f = (e - 0.5) * 2
            pts.append((p2[0] + (p3[0] - p2[0]) * f, p2[1] + (p3[1] - p2[1]) * f))
        c.linha(pts, OURO_CLARO, 4)
    rot = o.get("texto")
    if rot:
        c.texto(50, 72, rot, 5.5, OURO_CLARO)
    brilhos(c, t, [(14, 12), (88, 70), (84, 10)])


ILUSTRACOES = {
    "casa": casa, "casa_travada": casa_travada, "casa_presente": casa_presente,
    "familia": familia, "conflito": conflito, "documento": documento, "cartorio": cartorio,
    "aliquota": aliquota, "ampulheta": ampulheta, "calendario": calendario,
    "grafico_alta": grafico_alta, "balanca": balanca, "conversa": conversa, "lupa": lupa,
    "casa_velha": casa_velha, "casa_nova": casa_nova, "casa_reforma": casa_reforma,
    "martelo": martelo, "placa_vendido": placa_vendido,
    "pessoa_cama": pessoa_cama, "escudo": escudo,
}


def desenhar(nome, px, t, opcoes=None):
    """Retorna RGBA px×px da ilustração no instante t (s desde que entrou), com 'pop' de entrada."""
    if nome not in ILUSTRACOES:
        raise ValueError(f"ilustração desconhecida: {nome}. Opções: {', '.join(ILUSTRACOES)}")
    c = Tela(px)
    ILUSTRACOES[nome](c, t, opcoes or {})
    img = c.img.resize((px, px), Image.LANCZOS)
    esc = back_out(t / 0.35) * (1 + 0.012 * math.sin(t * 2.5))
    if abs(esc - 1) > 0.002:
        n = max(1, int(px * esc))
        im2 = img.resize((n, n), Image.BILINEAR)
        out = Image.new("RGBA", (px, px), (0, 0, 0, 0))
        off = (px - n) // 2
        if off >= 0:
            out.alpha_composite(im2, (off, off))
        else:
            out.alpha_composite(im2.crop((-off, -off, -off + px, -off + px)), (0, 0))
        img = out
    if t < 0.12:
        a = t / 0.12
        img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return img
