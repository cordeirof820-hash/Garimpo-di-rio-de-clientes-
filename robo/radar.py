"""
RADAR SEMANAL DE OPORTUNIDADES (sem IA, sem token).

Etapa 1 do formato novo do escritório:
  1. Radar semanal (este arquivo): lista curta por cliente, com foto, descrição,
     localização, links e PRÉ-VIABILIDADE automática (lance máximo para o ROI do
     cliente, ROI estimado no preço, capital total e alertas).
  2. Pré-viabilidade de 1 página: só nos imóveis que o cliente marcar.
  3. Viabilidade completa (dossiê): perto do leilão, depois de conferir que ele
     continua ativo.

Entrada: o JSON do coletor (robo/coletar_anuncios.js).
Uso: python robo/radar.py dados/anuncios/2026-12-14.json [--cliente slug] [--data AAAA-MM-DD]
Saída: relatorios/radar/AAAA-MM-DD_<cliente>.pdf (+ .csv)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import re
import json
import statistics
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import garimpo as g  # noqa: E402

from reportlab.lib.colors import HexColor  # noqa: E402
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.platypus import Paragraph as _Paragraph  # noqa: E402
from reportlab.platypus import (Image, KeepTogether, PageBreak,  # noqa: E402
                                SimpleDocTemplate, Spacer, Table, TableStyle)

def maiuscula_apos_dois_pontos(t: str) -> str:
    """Regra do escritório: depois de dois-pontos, sempre letra maiúscula."""
    return re.sub(r"(:(?:</b>|</u>|</i>|</font>)*\s+(?:<[^>]+>\s*)*)([a-zà-ÿ])",
                  lambda m: m.group(1) + m.group(2).upper(), t)


def Paragraph(texto, *a, **k):  # noqa: N802
    return _Paragraph(maiuscula_apos_dois_pontos(str(texto)), *a, **k)


MODELOS = g.RAIZ / "modelos"
PASTA_RADAR = g.PASTA_RELATORIOS / "radar"
ARQ_DATAS = g.PASTA_DADOS / "datas_caixa.csv"   # nº Caixa;data (preenchido pela equipe ou pelo robô local)
MAX_ITENS = 8            # radar curto: o diferencial é o filtro, não o volume
MIN_COMPARAVEIS = 6     # mínimo de anúncios do mesmo bairro/metragem para estimar a venda
LANCE_MIN_ESCRITORIO = 180000  # regra da Dra.: assessoria é 6% da arrematação; abaixo disso não compensa
ROI_MIN_ESCRITORIO = 30  # regra da Dra.: abaixo de 30% o imóvel nunca aparece (cliente pode exigir mais)

PRETO, CINZA, OURO = HexColor("#222222"), HexColor("#6b6b6b"), HexColor("#a8843c")
VERDE, AMARELO, VERMELHO = HexColor("#2e7d32"), HexColor("#b7791f"), HexColor("#b3261e")
S = {
    "tit": ParagraphStyle("tit", fontName="Times-Bold", fontSize=16, alignment=TA_CENTER, leading=20),
    "sub": ParagraphStyle("sub", fontName="Times-Roman", fontSize=11.5, alignment=TA_CENTER,
                          textColor=CINZA, leading=15),
    "txt": ParagraphStyle("txt", fontName="Times-Roman", fontSize=11, leading=15, alignment=TA_JUSTIFY),
    "h": ParagraphStyle("h", fontName="Times-Bold", fontSize=12.5, leading=15),
    "c": ParagraphStyle("c", fontName="Times-Roman", fontSize=9.6, leading=12.2),
    "cb": ParagraphStyle("cb", fontName="Times-Bold", fontSize=9.6, leading=12.2),
    "nota": ParagraphStyle("nota", fontName="Helvetica", fontSize=7.5, leading=9.5, textColor=CINZA,
                           alignment=TA_JUSTIFY),
}


# ------------------------------------------------------------------ valor de mercado
def valor_mercado(im: dict) -> tuple[float | None, int, str]:
    """Estimativa CONSERVADORA (margem de gordura): 1º quartil (P25) do R$/m² dos anúncios
    comuns do mesmo bairro, com área parecida (70% a 140%) e quartos parecidos (±1).
    Exige no mínimo MIN_COMPARAVEIS anúncios; sem base suficiente devolve None e o imóvel
    não entra no radar (nunca inventa)."""
    area, q = im.get("area"), im.get("quartos")
    if area and area < 25 and (q or 0) >= 2:
        return None, 0, "área do anúncio inconsistente"  # ex.: 20 m² com 4 quartos
    # MESMO bairro de verdade: a página de bairro do portal mistura bairros vizinhos,
    # então só vale o anúncio cujo link traz o bairro do imóvel
    marca = "-" + re.sub(r"[^a-z0-9]+", "-", g.norm(im.get("bairro") or "")).strip("-") + "-"
    comps = [c for c in im.get("comparaveis", [])
             if c.get("preco") and c["preco"] > 30000 and not c.get("leilao")
             and marca != "--" and marca in (c.get("link") or "")
             and (not q or not c.get("quartos") or abs(c["quartos"] - q) <= 1)]
    valor, n, metodo = None, 0, "sem comparáveis suficientes: A APURAR"
    if area:
        # mesma metragem primeiro (±25%); se houver poucos anúncios, abre para 70%-140%
        for lo, hi, rot in ((0.75, 1.25, "mesma metragem"), (0.7, 1.4, "metragem parecida")):
            par = [c["preco"] / c["area"] for c in comps if c.get("area") and lo * area <= c["area"] <= hi * area]
            if len(par) >= MIN_COMPARAVEIS:
                valor, n = statistics.quantiles(par, n=4)[0] * area, len(par)
                metodo = f"P25 do R$/m² dos anúncios do bairro, {rot}"
                break
    if valor is None and q and not area:   # só sem área no anúncio; com área a regra é mesma metragem
        mq = [c["preco"] for c in comps if c.get("quartos") == q]
        if len(mq) >= MIN_COMPARAVEIS:
            valor, n, metodo = statistics.quantiles(mq, n=4)[0], len(mq), f"P25 dos anúncios com {q} quartos"
    if valor and n < MIN_COMPARAVEIS:
        # poucos anúncios parecidos: sem base segura, o imóvel não entra no radar
        return None, n, "comparáveis insuficientes"
    return valor, n, metodo


def carregar_datas() -> dict:
    """Datas de leilão/licitação da Caixa: o site da Caixa bloqueia a nuvem, então a data vem
    deste arquivo (equipe abre o link da Caixa e anota, ou o robô roda num computador local)."""
    if not ARQ_DATAS.exists():
        return {}
    out = {}
    for linha in ARQ_DATAS.read_text(encoding="utf-8-sig").splitlines()[1:]:
        p = [x.strip() for x in linha.split(";")]
        if len(p) >= 2 and p[0] and p[1]:
            out[p[0]] = p[1]
    return out


def texto_data(b: dict, datas: dict) -> str | None:
    if "direta" in g.norm(b.get("modalidade") or ""):
        return "Venda direta: Compra imediata, sem data de leilão"
    return datas.get(b.get("id_caixa") or "") or b.get("data_leilao")


def texto_venda(b: dict) -> str:
    """Quem vende e como: Caixa (via Chaves na Mão) ou o leiloeiro (Mega, Zuk...)."""
    if b.get("fonte", "chavesnamao") == "chavesnamao":
        return f"Caixa · {b.get('modalidade') or 'Leilão'}" + (f" · nº {b['id_caixa']}" if b.get("id_caixa") else "")
    return f"{b.get('vendedor') or b['fonte']} · {b.get('modalidade') or 'Leilão'}"


def forma_pagamento(b: dict) -> str | None:
    """Parcelamento/financiamento: Caixa que não é 'somente à vista' aceita financiamento;
    leilão judicial aceita proposta parcelada (art. 895 do CPC)."""
    if b.get("fonte", "chavesnamao") == "chavesnamao":
        return None if b.get("so_a_vista") else "Financiamento: A Caixa aceita financiamento neste imóvel (conferir no edital)."
    txt = g.norm(f"{b.get('modalidade') or ''} {b.get('vendedor') or ''} {b.get('titulo') or ''}")
    if re.search(r"judicial|vara|tribunal|justica|trabalho", txt) and "extrajudicial" not in txt:
        return "Parcelamento: Leilão judicial aceita proposta parcelada (art. 895 do CPC); conferir as condições no edital."
    return None


def para_robo(im: dict) -> dict:
    """Converte o anúncio coletado no formato que o garimpo.py usa."""
    end = (im.get("endereco") or "").replace("Baixar edital e anexos", "").replace(
        "Baixar matrícula do imóvel", "").strip()
    return {
        "id": im.get("id_caixa") or im["chave"], "uf": im.get("uf") or "PR", "cidade": im.get("cidade") or "",
        "bairro": im.get("bairro") or "", "endereco": end, "tipo": im["tipo"],
        "modalidade": im.get("modalidade") or "", "preco": im.get("preco"), "avaliacao": None,
        "desconto": None, "area_privativa": im.get("area"), "area_total": im.get("area_maior"),
        "area_terreno": im.get("area_maior") if im["tipo"] == "Casa" else None,
        "quartos": im.get("quartos"), "vagas": im.get("vagas"), "descricao": im.get("descricao") or "",
        "link": im.get("link_caixa") or im.get("link"), "detalhe": {"ocupado": im.get("ocupado")},
        # casa em condomínio (ex.: "CASA 04 COND ROMA"): mesma reserva de condomínio do apartamento
        "em_condominio": bool(re.search(r"\bCOND\b|CONDOMINIO|CONDOMÍNIO|\bCASA (?:N[º°O]\.? ?)?\d+|RESIDENCIAL|SOBRADO N",
                                        (end + " " + (im.get("descricao") or "")).upper())),
    }


def alertas(im: dict, r: dict, c: dict) -> list[str]:
    a = []
    cond = g.norm(im.get("regra_condominio") or "")
    if im["tipo"] == "Apartamento" or para_robo(im)["em_condominio"]:
        if im.get("fonte", "chavesnamao") != "chavesnamao":
            a.append("Condomínio: Conferir no edital quem paga a dívida de condomínio e consultar o TJPR; "
                     "a conta já reserva 10% da avaliação.")
        elif "10%" in cond:
            a.append("Condomínio: comprador paga até 10% da avaliação (reserva incluída na conta). "
                     "Consultar dívida no TJPR: se for menor, a conta melhora; vale acordo com o condomínio.")
        else:
            a.append("Condomínio INTEGRAL do comprador: consultar o TJPR antes de qualquer passo; "
                     "a reserva de 10% da conta pode não bastar.")
    if im.get("gravame"):
        a.append("Anúncio informa penhora/gravame/indisponibilidade na matrícula.")
    if im.get("ocupado") is True:
        a.append("Ocupado: conta já inclui desocupação e +6 meses.")
    elif im.get("ocupado") is None:
        a.append("Ocupação: O anúncio não informa; a pré-viabilidade considera desocupado.")
    if im.get("preco") and r.get("venda_estimada") and im["preco"] < 0.35 * r["venda_estimada"] / 0.9:
        a.append("Preço muito abaixo dos anúncios do bairro: Na pré-análise documental, confirmar o padrão e o "
                 "estado do imóvel e a localização exata dentro do bairro.")
    if im.get("so_a_vista"):
        a.append("Somente à vista.")
    if c.get("exige_parcelamento_ou_financiamento") and forma_pagamento(im):
        a.append(forma_pagamento(im))
    if im.get("fonte", "chavesnamao") == "chavesnamao" and not im.get("id_caixa"):
        a.append("Anúncio sem número da Caixa: conferir a origem antes de seguir.")
    return a


def classificar(lista: list[dict], c: dict, custos: dict) -> list[dict]:
    vistos, out, datas = set(), [], carregar_datas()
    for bruto in lista:
        chave = bruto.get("id_caixa") or bruto["chave"]
        if chave in vistos:
            continue
        vistos.add(chave)
        im = para_robo(bruto)
        mercado, n, metodo = valor_mercado(bruto)
        if mercado and im["preco"]:
            im["avaliacao"] = mercado          # Caixa usa avaliação próxima do mercado
            im["desconto"] = (1 - im["preco"] / mercado) * 100
        # no radar quem decide é a conta (ROI e capital), não os cortes grossos de preço/desconto
        corte = g.motivo_corte(im, {**c, "preco_min": 0, "desconto_min": 0})
        if (im["preco"] or 0) < c.get("lance_min", LANCE_MIN_ESCRITORIO):
            continue    # imóvel barato demais para o escritório (6% da arrematação)
        if c.get("exige_parcelamento_ou_financiamento") and not forma_pagamento(bruto):
            continue    # cliente só compra parcelado (judicial) ou financiado
        if corte or not mercado:
            continue
        r = g.roi_estimado(im, c, custos)
        roi, lmax = r["roi"], r["lance_max_roi"]
        if c.get("capital_max") and r["capital"] > c["capital_max"]:
            status = None
        elif roi >= max(c["roi_min"], ROI_MIN_ESCRITORIO) / 100:
            status = "PRÉ-VIÁVEL"
        else:
            status = None
        if not status:
            continue
        out.append({"bruto": bruto, "im": im, "calc": r, "mercado": mercado, "n_comps": n,
                    "metodo": metodo, "status": status, "data": texto_data(bruto, datas), "alertas": alertas(bruto, r, c)})
    out.sort(key=lambda x: -x["calc"]["roi"])
    return out[:MAX_ITENS]


# ------------------------------------------------------------------------- PDF
def _pagina(canvas, doc):
    w, h = A4
    canvas.saveState()
    logo, rod = MODELOS / "logo.png", MODELOS / "rodape.png"
    if logo.exists():
        canvas.drawImage(str(logo), (w - 3 * cm) / 2, h - 3.3 * cm, 3 * cm, 3 * cm,
                         mask="auto", preserveAspectRatio=True)
    if rod.exists():
        canvas.drawImage(str(rod), 1.4 * cm, 0.5 * cm, 6.5 * cm, 2.6 * cm,
                         mask="auto", preserveAspectRatio=True)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(CINZA)
    canvas.drawRightString(w - 1.6 * cm, 1.0 * cm, f"Radar de oportunidades · página {doc.page}")
    canvas.restoreState()


def _foto(url: str | None, larg=6.2 * cm, alt=4.6 * cm):
    if not url:
        return Paragraph("<i>sem foto no anúncio</i>", S["c"])
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/124"})
        dados = urllib.request.urlopen(req, timeout=25).read()
        img = Image(io.BytesIO(dados))
        f = min(larg / img.imageWidth, alt / img.imageHeight)
        img.drawWidth, img.drawHeight = img.imageWidth * f, img.imageHeight * f
        return img
    except Exception:  # noqa: BLE001
        return Paragraph("<i>foto indisponível: ver no link</i>", S["c"])


def _link(url, txt):
    return f'<link href="{url}" color="#1a56a8"><u>{txt}</u></link>'


def cartao(n: int, it: dict, c: dict) -> list:
    b, im, r = it["bruto"], it["im"], it["calc"]
    cor = VERDE if it["status"] == "PRÉ-VIÁVEL" else AMARELO
    mapa = "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(
        f"{im['endereco'] or im['bairro']}, {im['cidade']} PR")
    area = f"{b['area']:.0f} m²" if b.get("area") else "área a conferir"
    if im["tipo"] == "Casa" and b.get("area_maior"):
        area += f" construídos · terreno {b['area_maior']:.0f} m²"
    qv = " · ".join(x for x in [f"{b['quartos']} quartos" if b.get("quartos") else "",
                                f"{b['vagas']} vaga(s)" if b.get("vagas") else ""] if x)
    cab = Paragraph(f'<font color="{cor.hexval()}"><b>{it["status"]}</b></font> &nbsp; '
                    f'<b>{n}. {im["tipo"]} · {im["bairro"]}, {im["cidade"]}</b>', S["h"])
    dados = [
        [Paragraph("<b>Endereço</b>", S["cb"]), Paragraph(f'{im["endereco"] or "conferir no link"} · '
                                                         f'{_link(mapa, "ver no mapa")}', S["c"])],
        [Paragraph("<b>Imóvel</b>", S["cb"]), Paragraph(f"{area}{' · ' + qv if qv else ''}"
                                                       f"{'<br/>' + b['descricao'] if b.get('descricao') else ''}", S["c"])],
        [Paragraph("<b>Venda</b>", S["cb"]), Paragraph(texto_venda(b), S["c"])],
        [Paragraph("<b>Data</b>", S["cb"]), Paragraph(f"<b>{it['data']}</b>", S["c"])],
        [Paragraph("<b>Preço</b>", S["cb"]), Paragraph(f"<b>{g.brl(im['preco'])}</b>", S["c"])],
        [Paragraph("<b>Mercado (estim.)</b>", S["cb"]),
         Paragraph(f"{g.brl(it['mercado'])} <font color='#6b6b6b'>({it['n_comps']} anúncios; {it['metodo']})</font>", S["c"])],
        [Paragraph("<b>Lance máx. p/ ROI</b>", S["cb"]),
         Paragraph(f"<b>{g.brl(r['lance_max_roi'])}</b> (ROI {c['roi_min']}%)", S["c"])],
        [Paragraph("<b>No preço atual</b>", S["cb"]),
         Paragraph(f"ROI <b>{r['roi'] * 100:.0f}%</b> · lucro {g.brl(r['lucro'])} · "
                   f"capital total {g.brl(r['capital'])}", S["c"])],
        [Paragraph("<b>Links</b>", S["cb"]),
         Paragraph(" · ".join(x for x in [_link(b["link_caixa"], "página na Caixa") if b.get("link_caixa") else "",
                                          _link(b["link"], "anúncio com fotos" if b.get("fonte", "chavesnamao") == "chavesnamao"
                                                else "página do leiloeiro")] if x), S["c"])],
    ]
    t_dados = Table(dados, colWidths=[3.0 * cm, 7.6 * cm])
    t_dados.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5), ("TOPPADDING", (0, 0), (-1, -1), 1.5)]))
    bloco = Table([[_foto(b.get("foto")), t_dados]], colWidths=[6.5 * cm, 10.7 * cm])
    bloco.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    al = Paragraph("<b>Atenção:</b> " + " · ".join(it["alertas"]), S["nota"])
    caixa = Table([[cab], [bloco], [al]], colWidths=[17.4 * cm])
    caixa.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, OURO), ("LINEBELOW", (0, 0), (-1, 0), 0.4, OURO),
                               ("BACKGROUND", (0, 0), (-1, 0), HexColor("#faf6ec")),
                               ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]))
    return [KeepTogether([caixa]), Spacer(1, 10)]


def gerar_pdf(c: dict, itens: list[dict], hoje: dt.date, total: int, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    nome = c["nome"].upper()
    e = [Paragraph("RADAR SEMANAL DE OPORTUNIDADES", S["tit"]),
         Paragraph(f"{nome} · semana de {hoje:%d/%m/%Y}", S["sub"]), Spacer(1, 10)]
    criterios = (f"{c.get('regiao_texto') or ', '.join(c['cidades'][:6])} · {', '.join(c['tipos']).replace('casa', 'casas').replace('apartamento', 'apartamentos')}"
                 f" · operação de {g.brl(c.get('capital_min'))} a {g.brl(c.get('capital_max'))} · ROI mínimo {c['roi_min']}% · "
                 f"{c.get('pagamento', '')} · {c.get('finalidade', '')}")
    e.append(Paragraph(
        f"Selecionamos para vocês os imóveis em leilão (Caixa, bancos e leiloeiros do Paraná) que passaram no nosso filtro "
        f"(<i>{criterios}</i>). Analisamos {total} imóveis nesta semana; abaixo estão os melhores, já com a "
        f"<b>pré-viabilidade</b>: o valor de mercado estimado, o <b>lance máximo</b> que mantém o retorno "
        f"mínimo depois de todos os custos, e os pontos de atenção.", S["txt"]))
    e.append(Spacer(1, 4))
    e.append(Paragraph(
        "<b>Como usar:</b> vejam as fotos e a localização e nos digam quais interessam. Para esses, "
        "fazemos a análise documental (edital, matrícula, ocupação, processos e dívidas) e, perto da data, "
        "a viabilidade completa para o lance. "
        f"Todos os imóveis abaixo são <font color='{VERDE.hexval()}'><b>PRÉ-VIÁVEIS</b></font>: no preço "
        "atual a conta já fecha com o retorno mínimo.", S["txt"]))
    e.append(Spacer(1, 10))
    if not itens:
        e.append(Paragraph("Nesta semana nenhum imóvel chegou perto do retorno mínimo. Seguimos monitorando.", S["txt"]))
    for n, it in enumerate(itens, 1):
        e += cartao(n, it, c)
    e.append(Spacer(1, 6))
    e.append(Paragraph(
        "Pré-viabilidade automática, com valores estimados: valor de mercado conservador (1º quartil dos "
        "anúncios do bairro, mesma metragem, com no mínimo 6 anúncios); custos de comissão, assessoria, ITBI, registro, reforma, despesas mensais, desocupação, "
        "corretagem e IR; em apartamentos da Caixa, reserva de 10% da avaliação para condomínio. "
        "Não substitui a viabilidade completa nem a análise jurídica, que é feita antes de qualquer lance. "
        "Não há garantia de resultado.", S["nota"]))
    doc = SimpleDocTemplate(str(destino), pagesize=A4, topMargin=3.8 * cm, bottomMargin=3.3 * cm,
                            leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            title=f"Radar semanal – {c['nome']}", author="Fernanda Cordeiro Advocacia")
    doc.build(e, onFirstPage=_pagina, onLaterPages=_pagina)
    return destino


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("json", nargs="+", help="arquivo(s) do coletor")
    ap.add_argument("--cliente")
    ap.add_argument("--data")
    a = ap.parse_args()
    hoje = dt.date.fromisoformat(a.data) if a.data else dt.date.today()
    lista = []
    for arq in a.json:
        lista += json.loads(Path(arq).read_text(encoding="utf-8"))["imoveis"]
    cfg = g.carregar_config()
    for c in g.carregar_clientes(a.cliente):
        if not c.get("ativo", True) or c["slug"].startswith("exemplo"):
            continue
        itens = classificar(lista, c, cfg["custos"])
        # trava: preço abaixo de 40% da estimativa quase sempre é casa antiga/ruim comparada com casa nova.
        # Não vai sozinho ao cliente: sai numa lista interna para olhar foto e padrão antes.
        conferir = [it for it in itens if it["im"]["preco"] < 0.40 * it["mercado"]]
        if conferir:
            arq = PASTA_RADAR / f"{hoje}_{c['slug']}_CONFERIR_PADRAO.csv"
            arq.parent.mkdir(parents=True, exist_ok=True)
            with open(arq, "w", encoding="utf-8-sig") as f:
                f.write("numero_caixa;preco;mercado_estimado;roi;link_caixa;anuncio;endereco\n")
                for it in conferir:
                    b = it["bruto"]
                    f.write(f"{b.get('id_caixa') or ''};{it['im']['preco']:.0f};{it['mercado']:.0f};"
                            f"{it['calc']['roi'] * 100:.0f}%;{b.get('link_caixa') or ''};{b['link']};{it['im']['endereco']}\n")
            print(f"  {len(conferir)} imóvel(is) com preço suspeito (conferir foto/padrão) -> {arq}")
            itens = [it for it in itens if it not in conferir]
        faltam = [it for it in itens if not it["data"]]
        if faltam:
            # relatório vai pronto: sem data, o imóvel não entra no PDF; a lista sai para a equipe
            arq = PASTA_RADAR / f"{hoje}_{c['slug']}_FALTA_DATA.csv"
            arq.parent.mkdir(parents=True, exist_ok=True)
            with open(arq, "w", encoding="utf-8-sig") as f:
                f.write("numero_caixa;data;link_caixa;endereco\n")
                for it in faltam:
                    b = it["bruto"]
                    f.write(f"{b.get('id_caixa') or ''};;{b.get('link_caixa') or b['link']};{it['im']['endereco']}\n")
            print(f"  {len(faltam)} imóvel(is) sem data -> {arq} (preencher e copiar para {ARQ_DATAS})")
            itens = [it for it in itens if it["data"]]
        pdf = gerar_pdf(c, itens, hoje, len({x.get("id_caixa") or x["chave"] for x in lista}),
                        PASTA_RADAR / f"{hoje}_{c['slug']}.pdf")
        with open(pdf.with_suffix(".csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["status", "tipo", "cidade", "bairro", "endereco", "modalidade", "preco", "mercado_estimado",
                        "lance_max_roi", "roi_no_preco", "capital_total", "n_caixa", "link_caixa", "anuncio"])
            for it in itens:
                b, im, r = it["bruto"], it["im"], it["calc"]
                w.writerow([it["status"], im["tipo"], im["cidade"], im["bairro"], im["endereco"], im["modalidade"],
                            f"{im['preco']:.0f}", f"{it['mercado']:.0f}", f"{r['lance_max_roi']:.0f}",
                            f"{r['roi'] * 100:.1f}", f"{r['capital']:.0f}", b.get("id_caixa") or "",
                            b.get("link_caixa") or "", b["link"]])
        print(f"{c['nome']}: {len(itens)} no radar -> {pdf}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
