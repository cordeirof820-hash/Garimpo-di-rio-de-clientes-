"""
Pré-dossiê automático (sem IA) no modelo "VIABILIDADE ARAUCÁRIA" da
Fernanda Cordeiro Advocacia, para imóveis da Caixa.

Preenche sozinho o que vem do anúncio da Caixa e deixa "A APURAR" o que
depende de matrícula, processos, prefeitura e comparáveis. Esses campos são
completados depois (equipe + skill viabilidade-leilao-cliente).
"""
from __future__ import annotations

import io
import re
import urllib.request
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph as _Paragraph  # noqa: E402
from reportlab.platypus import (Image, KeepTogether, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

def maiuscula_apos_dois_pontos(t: str) -> str:
    """Regra do escritório: depois de dois-pontos, sempre letra maiúscula."""
    return re.sub(r"(:(?:</b>|</u>|</i>|</font>)*\s+(?:<[^>]+>\s*)*)([a-zà-ÿ])",
                  lambda m: m.group(1) + m.group(2).upper(), t)


def Paragraph(texto, *a, **k):  # noqa: N802
    return _Paragraph(maiuscula_apos_dois_pontos(str(texto)), *a, **k)


MODELOS = Path(__file__).resolve().parent.parent / "modelos"
LOGO = MODELOS / "logo.png"
RODAPE = MODELOS / "rodape.png"
URL_FOTO = "https://venda-imoveis.caixa.gov.br/fotos/F{id}21.jpg"

PRETO = HexColor("#222222")
CINZA = HexColor("#777777")
VERMELHO = HexColor("#b3261e")

TIT = ParagraphStyle("tit", fontName="Times-Bold", fontSize=13, alignment=TA_CENTER,
                     textColor=PRETO, spaceAfter=10)
SEC = ParagraphStyle("sec", fontName="Times-Bold", fontSize=12, leftIndent=2.5 * cm,
                     spaceBefore=14, spaceAfter=6, textColor=PRETO)
TXT = ParagraphStyle("txt", fontName="Times-Roman", fontSize=12, leading=17,
                     alignment=TA_JUSTIFY, firstLineIndent=2.5 * cm, textColor=PRETO)
LIN = ParagraphStyle("lin", parent=TXT, firstLineIndent=0, leftIndent=2.5 * cm)
APURAR = ParagraphStyle("ap", parent=LIN, textColor=VERMELHO, fontName="Times-Bold")
NOTA = ParagraphStyle("nota", fontName="Helvetica", fontSize=8, textColor=CINZA,
                      alignment=TA_CENTER)
CEL = ParagraphStyle("cel", fontName="Times-Roman", fontSize=10, leading=12)


def _pagina(canvas, doc):
    w, h = A4
    canvas.saveState()
    if LOGO.exists():
        canvas.drawImage(str(LOGO), (w - 5.2 * cm) / 2, h - 5.6 * cm, 5.2 * cm, 5.2 * cm,
                         mask="auto", preserveAspectRatio=True)
    if RODAPE.exists():
        canvas.drawImage(str(RODAPE), 1.6 * cm, 0.6 * cm, 9.5 * cm, 4.1 * cm,
                         mask="auto", preserveAspectRatio=True)
    canvas.restoreState()


def _foto(imovel_id: str):
    try:
        req = urllib.request.Request(URL_FOTO.format(id=imovel_id),
                                     headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            dados = r.read()
        if len(dados) < 2000:
            return None
        img = Image(io.BytesIO(dados))
        larg = 11 * cm
        img.drawHeight = larg * img.imageHeight / img.imageWidth
        img.drawWidth = larg
        return img
    except Exception:  # noqa: BLE001
        return None


def _brl(v):
    if v in (None, ""):
        return "A APURAR"
    return "R$ " + f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _ou_apurar(v):
    return v if v not in (None, "", []) else "A APURAR"


def _sim_nao(v):
    return "A APURAR" if v is None else ("Sim" if v else "Não")


def gerar_pre_dossie(im: dict, cliente: dict, pasta: Path, baixar_foto: bool = True) -> Path:
    det = im.get("detalhe") or {}
    cidade = (im.get("cidade") or "").title()
    pasta.mkdir(parents=True, exist_ok=True)
    nome_arq = re.sub(r"[^a-z0-9]+", "-", f"{cidade}-{im['bairro']}-{im['id']}".lower()).strip("-")
    arq = pasta / f"pre-dossie-{nome_arq}.pdf"

    doc = SimpleDocTemplate(str(arq), pagesize=A4, topMargin=6.2 * cm, bottomMargin=5 * cm,
                            leftMargin=2.6 * cm, rightMargin=2.6 * cm,
                            title=f"Viabilidade {cidade}", author="Fernanda Cordeiro Advocacia")
    e = []
    e.append(Paragraph("RASCUNHO AUTOMÁTICO – completar os campos em vermelho (A APURAR) "
                       "antes de enviar ao cliente", NOTA))
    e.append(Spacer(1, 6))
    e.append(Paragraph(f"<u>IMÓVEL {cidade.upper()}:</u>", TIT))

    foto = _foto(im["id"]) if baixar_foto else None
    if foto:
        foto.hAlign = "CENTER"
        e.append(foto)
    else:
        e.append(Paragraph("FOTO: A APURAR (copiar da galeria do anúncio)", APURAR))

    e.append(Paragraph("<u>ENDEREÇO:</u>", SEC))
    e.append(Paragraph(f"{im.get('endereco','')}, {im.get('bairro','').title()}, "
                       f"{cidade} – {im.get('uf','')}.", TXT))

    modalidade = (im.get("modalidade") or "").upper()
    e.append(Paragraph(f"<u>{modalidade}:</u>", SEC))
    e.append(Paragraph(f"Leiloeiro(a): {_ou_apurar(det.get('leiloeiro'))}", LIN))
    if det.get("datas_texto"):
        for d in det["datas_texto"]:
            e.append(Paragraph(d, LIN))
    elif det.get("datas_leilao"):
        for i, d in enumerate(det["datas_leilao"], 1):
            e.append(Paragraph(f"Data do {i}º Leilão - {d}", LIN))
    elif "direta" in modalidade.lower() or "online" in modalidade.lower():
        e.append(Paragraph("Venda sem data de leilão (conferir prazo no anúncio).", LIN))
    else:
        e.append(Paragraph("Datas do leilão: A APURAR", APURAR))

    # no lugar do print do card da Caixa: os mesmos dados em tabela
    linhas = [
        ("Valor de avaliação", _brl(im.get("avaliacao"))),
        ("Preço / valor mínimo", _brl(im.get("preco"))),
        ("Valor mínimo 1º leilão", _ou_apurar(det.get("minimo_1"))),
        ("Valor mínimo 2º leilão", _ou_apurar(det.get("minimo_2"))),
        ("Desconto sobre a avaliação", f"{float(im.get('desconto') or 0):.0f}%"),
        ("Descrição", im.get("descricao", "")),
        ("Número do imóvel (Caixa)", im["id"]),
        ("Matrícula", _ou_apurar(det.get("matricula"))),
        ("Comarca / Ofício", f"{_ou_apurar(det.get('comarca'))} / {_ou_apurar(det.get('oficio'))}"),
        ("Inscrição imobiliária", _ou_apurar(det.get("inscricao"))),
        ("Edital", _ou_apurar(det.get("edital"))),
        ("Aceita FGTS", _sim_nao(det.get("fgts"))),
        ("Aceita financiamento", _sim_nao(det.get("financiamento"))),
        ("Condomínio (regra do anúncio)", _ou_apurar(det.get("regra_condominio"))),
        ("Tributos (regra do anúncio)", _ou_apurar(det.get("regra_tributos"))),
        ("Ocupação", {True: "Ocupado", False: "Desocupado"}.get(det.get("ocupado"), "A APURAR")),
        ("Link do anúncio", f"<link href='{im['link']}'>{im['link']}</link>"),
    ]
    dados = [[Paragraph(f"<b>{a}</b>", CEL),
              Paragraph(str(b), ParagraphStyle("v", parent=CEL,
                        textColor=VERMELHO if "A APURAR" in str(b) else PRETO))]
             for a, b in linhas]
    t = Table(dados, colWidths=[5.2 * cm, 10.4 * cm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, HexColor("#cccccc")),
                           ("BACKGROUND", (0, 0), (0, -1), HexColor("#f3ecd9")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    e.append(Spacer(1, 8))
    e.append(t)

    e.append(KeepTogether([
        Paragraph("<u>ANTIGO PROPRIETÁRIO:</u>", SEC),
        Paragraph("Nome e CPF conforme a matrícula (se casal, os dois): A APURAR", APURAR)]))

    e.append(Paragraph("<u>PROCESSOS:</u>", SEC))
    e.append(Paragraph("JUSTIÇA ESTADUAL (TJPR):", LIN))
    e.append(Paragraph("A APURAR – número, partes e situação de cada processo "
                       "(ou \"Não tem processos\").", APURAR))
    e.append(Paragraph("JUSTIÇA FEDERAL (eproc TRF4/JFPR):", LIN))
    e.append(Paragraph("A APURAR – obrigatório em imóvel da Caixa: ações dos ex-proprietários "
                       "contra a Caixa (anulação do leilão/consolidação, revisão, consignação, usucapião).",
                       APURAR))

    e.append(Paragraph("<u>IPTU + TAXA DE LIXO:</u>", SEC))
    insc = det.get("inscricao")
    e.append(Paragraph("A APURAR" + (f" – consultar a prefeitura pela inscrição {insc}" if insc else ""),
                       APURAR))
    if "condom" in (im.get("descricao", "") + str(det.get("regra_condominio", ""))).lower():
        e.append(Paragraph("<u>CONDOMÍNIO:</u>", SEC))
        e.append(Paragraph("A APURAR – declaração de débitos e ações de cobrança.", APURAR))

    e.append(Paragraph("<u>IMOVEIS PARA COMPARAR:</u>", SEC))
    for i in range(1, 4):
        e.append(Paragraph(f"• IMÓVEL {i} – A APURAR (foto, valor, área, características, link), "
                           f"mesma região: {im.get('bairro','').title()}, {cidade}.", APURAR))

    if cliente.get("observacoes"):
        e.append(Spacer(1, 14))
        e.append(Paragraph("Nota interna (apagar antes de enviar) – instruções do cliente "
                           f"{cliente['nome']}:", NOTA))
        for l in str(cliente["observacoes"]).strip().splitlines():
            e.append(Paragraph(l.replace("&", "&amp;").replace("<", "&lt;"), NOTA))

    doc.build(e, onFirstPage=_pagina, onLaterPages=_pagina)
    return arq
