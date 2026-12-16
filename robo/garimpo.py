#!/usr/bin/env python3
"""
Robô de garimpo diário de imóveis em leilão — Fernanda Cordeiro Advocacia.

NÃO usa IA e NÃO gasta token: baixa as listas públicas da Caixa, aplica os
filtros de cada cliente (pasta clientes/), faz a pré-triagem de ROI e gera
os relatórios em relatorios/AAAA-MM-DD/. Opcionalmente manda por e-mail.

Uso:
    python robo/garimpo.py                  # rodada normal (baixa da Caixa)
    python robo/garimpo.py --csv-dir pasta  # usa CSVs já baixados (teste)
    python robo/garimpo.py --cliente joao   # só um cliente
    python robo/garimpo.py --sem-detalhe    # não abre a página de cada imóvel
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import io
import json
import os
import re
import smtplib
import sys
import time
import unicodedata
import urllib.request
from email.message import EmailMessage
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
PASTA_CLIENTES = RAIZ / "clientes"
PASTA_DADOS = RAIZ / "dados"
PASTA_RELATORIOS = RAIZ / "relatorios"
ARQ_CONFIG = RAIZ / "config.yaml"
ARQ_HISTORICO = PASTA_DADOS / "historico.json"
ARQ_LEILOEIROS = PASTA_DADOS / "leiloeiros_junta.csv"   # relação oficial da Junta Comercial

URL_LISTA = "https://venda-imoveis.caixa.gov.br/listaweb/Lista_imoveis_{uf}.csv"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

PADROES_CLIENTE = {
    "ativo": True,
    "ufs": [],
    "cidades": [],
    "bairros": [],
    "bairros_excluir": [],
    "tipos": [],
    # Caixa: dívida de condomínio fica com o arrematante até 10% da avaliação (a Caixa paga o
    # que passar disso). Sem o valor real apurado, o robô reserva os 10% em apartamento.
    "reserva_condominio_apto": 0.10,
    "modalidades": [],
    "preco_min": 0,
    "preco_max": None,
    "desconto_min": 0,
    "area_min": None,
    "area_max": None,
    "quartos_min": None,
    "vagas_min": None,
    "palavras_incluir": [],
    "palavras_excluir": [],
    "exige_fgts": False,
    "exige_financiamento": False,
    "roi_min": 30,
    "aceita_ocupado": False,
    "custo_desocupacao": 4000,    # regra da Dra. (16/12/2026): desocupação custa no máximo R$ 4 mil
    "meses_extra_ocupado": 6,     # prazo extra até ter o imóvel livre
    "capital_min": None,     # piso do custo TOTAL da operação
    "capital_max": None,     # teto do custo TOTAL da operação (lance + todos os custos)
    "meta_semanal": 6,       # viáveis na PRÉ-TRIAGEM por semana (funil: ~1 em 5-6 sobrevive à análise)
    "meta_participacao": 1,  # imóveis prontos para dar lance por semana (meta final do escritório)
    "max_por_dia": 10,
    "finalidade": "revenda",
    "meses_revenda": 12,
    "reforma_m2": 300,
    "reforma_fixa": None,             # R$ fixo de reforma (substitui o R$/m²)
    "carregamento_mensal_fixo": None, # R$/mês de IPTU + manutenção (substitui o %)
    "pre_dossie": True,               # gera rascunho de dossiê dos viáveis
    "email": [],
}

PADROES_CONFIG = {
    "custos": {
        "comissao_leiloeiro": 0.05,     # leilão; venda direta = 0
        "itbi": 0.03,                   # padrão se a cidade não estiver em itbi_por_cidade
        "itbi_por_cidade": {"curitiba": 0.027},
        "registro_fixo": 10000,         # POP: custas, registro e certidões (valor fixo)
        "assessoria": 0.06,             # POP: assessoria 6% do lance
        "corretagem_revenda": 0.06,
        "ir_ganho_capital": 0.15,
        "desconto_liquidez": 0.10,      # avaliação Caixa -> preço realista de venda
        "carregamento_mensal": 0.004,   # condomínio+IPTU por mês, % do valor de venda
    },
    "email": {"ativo": False},
    "pausa_entre_requisicoes": 1.5,
    "dias_uteis_minimos": 5,   # POP: análise pronta 3 dias úteis antes + 2 de folga
}


# ----------------------------------------------------------------- utilidades
def norm(txt: str) -> str:
    """minúsculo, sem acento, sem espaço sobrando — para comparar textos."""
    txt = unicodedata.normalize("NFKD", str(txt or ""))
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", txt).strip().lower()


def num_br(txt) -> float | None:
    """'150.000,00' -> 150000.0"""
    if txt is None:
        return None
    s = str(txt).strip().replace("R$", "").replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def brl(v) -> str:
    if v is None:
        return "—"
    return "R$ " + f"{v:,.0f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v) -> str:
    return "—" if v is None else f"{v*100:.0f}%"


def lista(v) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def baixar(url: str, tentativas: int = 3) -> bytes:
    erro = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "*/*",
                "Referer": "https://venda-imoveis.caixa.gov.br/sistema/download-lista.asp"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            erro = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"falha ao baixar {url}: {erro}")


# ------------------------------------------------------------ leitura da Caixa
def ler_csv_caixa(conteudo: bytes, uf: str) -> list[dict]:
    texto = conteudo.decode("latin-1", errors="replace")
    linhas = texto.splitlines()
    ini = next((i for i, l in enumerate(linhas)
                if "imóvel" in l.lower() or "imovel" in norm(l)), None)
    if ini is None:
        return []
    leitor = csv.reader(io.StringIO("\n".join(linhas[ini:])), delimiter=";")
    cab = [norm(c) for c in next(leitor)]

    def col(*nomes):
        for n in nomes:
            for i, c in enumerate(cab):
                if n in c:
                    return i
        return None

    ix = {
        "id": col("n° do imovel", "no do imovel", "n do imovel", "imovel"),
        "uf": col("uf"),
        "cidade": col("cidade"),
        "bairro": col("bairro"),
        "endereco": col("endereco"),
        "preco": col("preco"),
        "avaliacao": col("valor de avaliacao", "avaliacao"),
        "desconto": col("desconto"),
        "descricao": col("descricao"),
        "modalidade": col("modalidade"),
        "link": col("link"),
    }
    out = []
    for row in leitor:
        if not row or len(row) < 5:
            continue
        g = lambda k: (row[ix[k]].strip() if ix[k] is not None and ix[k] < len(row) else "")  # noqa: E731
        imovel_id = re.sub(r"\D", "", g("id"))
        if not imovel_id:
            continue
        desc = g("descricao")
        out.append({
            "id": imovel_id,
            "uf": g("uf") or uf,
            "cidade": g("cidade"),
            "bairro": g("bairro"),
            "endereco": g("endereco"),
            "preco": num_br(g("preco")),
            "avaliacao": num_br(g("avaliacao")),
            "desconto": num_br(g("desconto")),
            "descricao": desc,
            "modalidade": g("modalidade"),
            "link": g("link") or
                    f"https://venda-imoveis.caixa.gov.br/sistema/detalhe-imovel.asp?hdnimovel={imovel_id}",
            **extrair_descricao(desc),
        })
    return out


def extrair_descricao(desc: str) -> dict:
    d = norm(desc)
    tipo = d.split(",")[0].strip() if d else ""

    def area(rotulo):
        m = re.search(r"([\d.,]+)\s*de area " + rotulo, d)
        v = num_br(m.group(1).replace(",", ".")) if m else None
        return v if v else None

    m_q = re.search(r"(\d+)\s*qto", d)
    m_v = re.search(r"(\d+)\s*vaga", d)
    return {
        "tipo": tipo,
        "area_privativa": area("privativa"),
        "area_total": area("total"),
        "area_terreno": area("do terreno"),
        "quartos": int(m_q.group(1)) if m_q else None,
        "vagas": int(m_v.group(1)) if m_v else None,
    }


def detalhe_caixa(imovel: dict) -> dict:
    """Melhor esforço: lê a página do imóvel na Caixa."""
    try:
        bruto = baixar(imovel["link"], tentativas=2).decode("latin-1", errors="replace")
    except Exception as e:  # noqa: BLE001
        return {"detalhe_erro": str(e)[:120]}
    return ler_detalhe(bruto)


def ler_detalhe(bruto: str) -> dict:
    """Extrai os campos do card da Caixa (modelo do dossiê Araucária)."""
    txt = html.unescape(re.sub(r"<[^>]+>", "\n", bruto))
    txt = "\n".join(l.strip() for l in txt.splitlines() if l.strip())
    t = norm(txt)

    def campo(rotulo, texto=txt):
        m = re.search(rotulo + r"\s*[:\-]?\s*([^\n]+)", texto, flags=re.I)
        return m.group(1).strip() if m else None

    datas = re.findall(r"data do (?:1|2|primeiro|segundo)?\S*\s*leilao\s*-?\s*(\d{2}/\d{2}/\d{4}(?:\s*-\s*\d{2}h\d{2})?)", t)
    if not datas:
        datas = re.findall(r"(\d{2}/\d{2}/\d{4})\s*-?\s*\d{2}h", t)
    datas = [d.split(" ")[0] for d in datas]
    datas_hora = re.findall(r"(Data do [12]\S* Leil[ãa]o\s*-\s*\d{2}/\d{2}/\d{4}\s*-\s*\d{2}h\d{2})", txt, flags=re.I)
    return {
        "datas_leilao": sorted(set(datas), key=lambda d: d[6:] + d[3:5] + d[:2]),
        "datas_texto": datas_hora,
        "leiloeiro": campo(r"Leiloeiro\(a\)") or campo("Leiloeiro"),
        "edital": campo("Edital"),
        "matricula": campo(r"Matr[íi]cula\(s\)"),
        "comarca": campo("Comarca"),
        "oficio": campo(r"Of[íi]cio"),
        "inscricao": campo(r"Inscri[çc][ãa]o imobili[áa]ria"),
        "minimo_1": campo(r"Valor m[íi]nimo de venda 1[ºo°] Leil[ãa]o"),
        "minimo_2": campo(r"Valor m[íi]nimo de venda 2[ºo°] Leil[ãa]o"),
        "regra_condominio": campo(r"Condom[íi]nio(?! ?MON)"),
        "regra_tributos": campo("Tributos"),
        "fgts": None if "fgts" not in t else not re.search(r"nao (?:aceita|permite)[^.]{0,40}fgts", t),
        "financiamento": None if "financiamento" not in t else
                         not re.search(r"(?:nao|sem)[^.]{0,30}financiamento", t),
        "ocupado": True if re.search(r"\bocupado", t) and "desocupado" not in t else
                   (False if "desocupado" in t else None),
    }


def proxima_data(datas, hoje):
    futuras = []
    for d in datas or []:
        try:
            x = dt.datetime.strptime(d, "%d/%m/%Y").date()
        except ValueError:
            continue
        if x >= hoje:
            futuras.append(x)
    return min(futuras) if futuras else None


def dias_uteis(de: dt.date, ate: dt.date) -> int:
    n, d = 0, de
    while d < ate:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def carregar_leiloeiros() -> dict:
    """Relação da Junta Comercial (JUCEPAR etc.): nome;matricula;junta;situacao;site"""
    if not ARQ_LEILOEIROS.exists():
        return {}
    out = {}
    with open(ARQ_LEILOEIROS, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            nome = norm(row.get("nome"))
            if nome and "cancel" not in norm(row.get("situacao")) and "suspen" not in norm(row.get("situacao")):
                out[nome] = row
    return out


def leiloeiro_registrado(nome: str | None, lista: dict):
    """True = está na relação da Junta; False = não está; None = não dá para saber."""
    if not nome or not lista:
        return None
    n = norm(nome)
    if n in lista:
        return True
    # tolera abreviações: todas as palavras do nome da lista presentes no anúncio, ou vice-versa
    pal = set(n.split())
    return any(set(k.split()) <= pal or pal <= set(k.split()) for k in lista)


# --------------------------------------------------------------- filtragem
def bate(valor: str, opcoes: list) -> bool:
    if not opcoes:
        return True
    v = norm(valor)
    return any(norm(o) in v or v in norm(o) for o in opcoes if norm(o))


def motivo_corte(im: dict, c: dict) -> str | None:
    if c["ufs"] and im["uf"].upper() not in [u.upper() for u in c["ufs"]]:
        return "UF"
    if c["cidades"] and not any(norm(x) == norm(im["cidade"]) for x in c["cidades"]):
        return "cidade"
    if c["bairros"] and not bate(im["bairro"], c["bairros"]):
        return "bairro"
    if c["bairros_excluir"] and any(norm(x) in norm(im["bairro"]) for x in c["bairros_excluir"]):
        return "bairro excluído"
    if c["tipos"] and not bate(im["tipo"], c["tipos"]):
        return "tipo"
    if c["modalidades"] and not bate(im["modalidade"], c["modalidades"]):
        return "modalidade"
    p = im["preco"] or 0
    if p < (c["preco_min"] or 0):
        return "preço abaixo"
    if c["preco_max"] and p > c["preco_max"]:
        return "preço acima"
    if c["desconto_min"] and (im["desconto"] or 0) < c["desconto_min"]:
        return "desconto"
    area = im["area_privativa"] or im["area_total"] or im["area_terreno"]
    if c["area_min"] and (area is None or area < c["area_min"]):
        return "área"
    if c["area_max"] and area and area > c["area_max"]:
        return "área"
    if c["quartos_min"] and (im["quartos"] or 0) < c["quartos_min"]:
        return "quartos"
    if c["vagas_min"] and (im["vagas"] or 0) < c["vagas_min"]:
        return "vagas"
    texto = norm(" ".join([im["descricao"], im["endereco"], im["bairro"]]))
    if c["palavras_incluir"] and not any(norm(w) in texto for w in c["palavras_incluir"]):
        return "palavra-chave"
    if any(norm(w) in texto for w in c["palavras_excluir"]):
        return "palavra excluída"
    return None


# ------------------------------------------------------- pré-triagem de ROI
def roi_estimado(im: dict, c: dict, custos: dict) -> dict:
    """Conta simplificada e conservadora. É PRÉ-TRIAGEM, não viabilidade."""
    lance, aval = im["preco"], im["avaliacao"]
    if not lance or not aval:
        return {"roi": None, "lance_max_roi": None}
    venda_direta = "direta" in norm(im["modalidade"])
    comissao = 0 if venda_direta else custos["comissao_leiloeiro"]
    area = im["area_privativa"] or im["area_total"] or 0
    # regra da Dra. (10/12/2026): SEMPRE considerar o imóvel ocupado (desocupação + 6 meses)
    ocupado = c.get("sempre_ocupado", True) or (im.get("detalhe") or {}).get("ocupado") is True
    casa_simples = ("casa" in norm(im.get("tipo") or "") and c.get("reforma_casa_simples") is not None
                    and area and area <= c.get("area_max_casa_simples", 90))
    reforma = (c["reforma_casa_simples"] if casa_simples
               else c["reforma_fixa"] if c.get("reforma_fixa") is not None else area * c["reforma_m2"]) \
        + (c["custo_desocupacao"] if ocupado else 0)
    venda = aval * (1 - custos["desconto_liquidez"])
    meses_cid = {norm(k): v for k, v in (c.get("meses_revenda_por_cidade") or {}).items()}
    meses = meses_cid.get(norm(im["cidade"]), c["meses_revenda"]) + (c["meses_extra_ocupado"] if ocupado else 0)
    carregamento = (c["carregamento_mensal_fixo"] if c.get("carregamento_mensal_fixo") is not None
                    else venda * custos["carregamento_mensal"]) * meses

    condominio = 0.0
    if ("apart" in norm(im.get("tipo") or "") or im.get("em_condominio")) and c.get("reserva_condominio_apto"):
        condominio = aval * c["reserva_condominio_apto"]
        if im.get("divida_condominio") is not None:   # valor apurado na consulta pública
            condominio = min(im["divida_condominio"], condominio)

    itbi = {norm(k): v for k, v in (custos.get("itbi_por_cidade") or {}).items()}.get(
        norm(im["cidade"]), custos["itbi"])

    def conta(l):
        # POP Etapa 7: ITBI sobre o lance (STJ Tema 1.113), custas fixas, assessoria 6%
        capital = (l * (1 + comissao + itbi + custos["assessoria"])
                   + custos["registro_fixo"] + reforma + carregamento + condominio)
        liquido = venda * (1 - custos["corretagem_revenda"])
        ganho = liquido - capital
        ir = max(ganho, 0) * custos["ir_ganho_capital"]
        return (ganho - ir) / capital, capital, ganho - ir

    roi, capital, lucro = conta(lance)
    # lance máximo que ainda entrega o ROI mínimo (busca binária)
    alvo, lo, hi = c["roi_min"] / 100, 0.0, venda
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if conta(mid)[0] >= alvo else (lo, mid)
    if c.get("capital_max"):
        # o capital cresce em linha reta com o lance: maior lance que cabe no capital do cliente
        base, um = conta(0)[1], conta(1)[1] - conta(0)[1]
        lo = min(lo, max((c["capital_max"] - base) / um, 0))
    return {"roi": roi, "capital": capital, "lucro": lucro,
            "venda_estimada": venda, "lance_max_roi": lo, "condominio": condominio}


# ------------------------------------------------------------- estado/histórico
def carregar_json(p: Path, padrao):
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return padrao


def semana(d: dt.date) -> str:
    a, s, _ = d.isocalendar()
    return f"{a}-W{s:02d}"


def carregar_clientes(so: str | None) -> list[dict]:
    clientes = []
    for arq in sorted(PASTA_CLIENTES.glob("*.yaml")):
        if arq.name.startswith("_"):
            continue  # _modelo.yaml etc.
        dados = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
        c = {**PADROES_CLIENTE, **dados, "slug": arq.stem}
        for k in ("ufs", "cidades", "bairros", "bairros_excluir", "tipos", "modalidades",
                  "palavras_incluir", "palavras_excluir", "email"):
            c[k] = lista(c[k])
        if not c.get("nome"):
            c["nome"] = arq.stem
        if so and so not in (c["slug"], norm(c["nome"])):
            continue
        if c["ativo"]:
            clientes.append(c)
    return clientes


def carregar_config() -> dict:
    cfg = yaml.safe_load(ARQ_CONFIG.read_text(encoding="utf-8")) if ARQ_CONFIG.exists() else {}
    cfg = cfg or {}
    out = {**PADROES_CONFIG, **cfg}
    out["custos"] = {**PADROES_CONFIG["custos"], **(cfg.get("custos") or {})}
    return out


# ------------------------------------------------------------------ relatório
CSS = """body{font-family:Arial,sans-serif;color:#222;max-width:1100px;margin:auto;padding:16px}
h1{color:#7a5c1e}h2{border-bottom:2px solid #c9a227;padding-bottom:4px;margin-top:28px}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{border:1px solid #ddd;padding:6px;vertical-align:top}
th{background:#f3ecd9;text-align:left}.ok{color:#1d7a36;font-weight:bold}.alerta{color:#b3261e;font-weight:bold}
.meta{padding:8px 12px;border-radius:6px;background:#f7f4ec;margin:8px 0}small{color:#666}"""


def tabela_html(itens: list[dict]) -> str:
    if not itens:
        return "<p><i>Nenhum imóvel novo hoje.</i></p>"
    lin = ["<table><tr><th>#</th><th>Cidade / bairro</th><th>Imóvel</th><th>Modalidade</th>"
           "<th>Lance</th><th>Avaliação</th><th>Desc.</th><th>ROI est.</th>"
           "<th>Lance máx. p/ ROI mín.</th><th>Datas / FGTS / financ.</th><th>Link</th></tr>"]
    for i, it in enumerate(itens, 1):
        det = it.get("detalhe") or {}
        extras = []
        if det.get("datas_leilao"):
            extras.append("Leilão: " + ", ".join(det["datas_leilao"]))
        if det.get("fgts") is not None:
            extras.append("FGTS: " + ("sim" if det["fgts"] else "não"))
        if det.get("financiamento") is not None:
            extras.append("Financ.: " + ("sim" if det["financiamento"] else "não"))
        if det.get("leiloeiro"):
            extras.append("Leiloeiro: " + html.escape(det["leiloeiro"]) + {True: " (Junta ✔)", False: " (NÃO consta na Junta)"}.get(det.get("leiloeiro_junta"), " (Junta: conferir)"))
        if it.get("obs"):
            extras.append("<b>" + html.escape(it["obs"]) + "</b>")
        if det.get("ocupado") is not None:
            extras.append("Ocupado" if det["ocupado"] else "Desocupado")
        roi = it["calc"]["roi"]
        cls = "ok" if it["viavel"] else ""
        lin.append(
            f"<tr><td>{i}</td><td>{html.escape(it['cidade'])}/{it['uf']}<br><small>{html.escape(it['bairro'])}</small></td>"
            f"<td>{html.escape(it['descricao'][:160])}<br><small>{html.escape(it['endereco'])}</small></td>"
            f"<td>{html.escape(it['modalidade'])}</td><td>{brl(it['preco'])}</td><td>{brl(it['avaliacao'])}</td>"
            f"<td>{(it['desconto'] or 0):.0f}%</td><td class='{cls}'>{pct(roi)}</td>"
            f"<td>{brl(it['calc'].get('lance_max_roi'))}</td><td><small>{'<br>'.join(extras) or '—'}</small></td>"
            f"<td><a href='{html.escape(it['link'])}'>abrir</a><br><small>nº {it['id']}</small></td></tr>")
    lin.append("</table>")
    return "\n".join(lin)


def gerar_relatorio(hoje: dt.date, resultados: list[dict], falhas: list[str]) -> Path:
    pasta = PASTA_RELATORIOS / hoje.isoformat()
    pasta.mkdir(parents=True, exist_ok=True)
    partes = [f"<html><head><meta charset='utf-8'><title>Garimpo {hoje:%d/%m/%Y}</title>"
              f"<style>{CSS}</style></head><body>",
              f"<h1>Garimpo diário — {hoje:%d/%m/%Y}</h1>",
              "<p><small>Pré-triagem automática (sem IA). ROI é <b>estimativa</b> a partir do valor de "
              "avaliação da Caixa com desconto de liquidez — não é viabilidade. Conferir edital, "
              "matrícula, ocupação e débitos antes de apresentar ao cliente.</small></p>"]
    if falhas:
        partes.append("<p class='alerta'>Falhas na coleta: " + html.escape("; ".join(falhas)) + "</p>")
    for r in resultados:
        c = r["cliente"]
        cls = "ok" if r["viaveis_semana"] >= c["meta_semanal"] else "alerta"
        partes.append(f"<h2>{html.escape(c['nome'])}</h2>")
        partes.append(f"<div class='meta'>Meta da semana: <span class='{cls}'>{r['viaveis_semana']} de "
                      f"{c['meta_semanal']}</span> opções viáveis (ROI ≥ {c['roi_min']}%). "
                      f"Hoje: {len(r['novos'])} novos que passaram nos filtros, {r['qtd_viaveis_hoje']} viáveis.</div>")
        if r.get("aviso"):
            partes.append(f"<p class='alerta'>{html.escape(r['aviso'])}</p>")
        partes.append(tabela_html(r["novos"]))
        if r.get("dossies"):
            partes.append("<p>Rascunhos de dossiê (modelo Araucária): " + ", ".join(
                f"<a href='dossies/{c['slug']}/{d.name}'>{html.escape(d.name)}</a>" for d in r["dossies"]) + "</p>")
        if r["cortes"]:
            resumo = ", ".join(f"{k}: {v}" for k, v in sorted(r["cortes"].items(), key=lambda x: -x[1])[:6])
            partes.append(f"<p><small>Cortados pelos filtros (região do cliente): {html.escape(resumo)}</small></p>")
        # CSV por cliente (para a skill de viabilidade / planilha)
        with open(pasta / f"{c['slug']}.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["viavel", "roi_estimado", "lance_max_roi", "id", "uf", "cidade", "bairro",
                        "endereco", "tipo", "area_privativa", "quartos", "vagas", "preco",
                        "avaliacao", "desconto", "modalidade", "datas_leilao", "link", "descricao"])
            for it in r["novos"]:
                det = it.get("detalhe") or {}
                w.writerow(["sim" if it["viavel"] else "não",
                            f"{it['calc']['roi']:.3f}" if it["calc"]["roi"] is not None else "",
                            f"{it['calc'].get('lance_max_roi') or 0:.0f}", it["id"], it["uf"],
                            it["cidade"], it["bairro"], it["endereco"], it["tipo"],
                            it["area_privativa"] or "", it["quartos"] or "", it["vagas"] or "",
                            it["preco"], it["avaliacao"], it["desconto"], it["modalidade"],
                            ",".join(det.get("datas_leilao") or []), it["link"], it["descricao"]])
    partes.append("</body></html>")
    arq = pasta / "resumo.html"
    arq.write_text("\n".join(partes), encoding="utf-8")
    return arq


def enviar_email(cfg: dict, arq: Path, hoje: dt.date, resultados: list[dict]) -> None:
    em = cfg.get("email") or {}
    if not em.get("ativo"):
        return
    senha = os.environ.get("GARIMPO_SMTP_SENHA") or em.get("senha")
    if not senha:
        print("E-mail ativo mas sem senha (defina GARIMPO_SMTP_SENHA). Pulando envio.")
        return
    destinos = set(lista(em.get("para")))
    for r in resultados:
        destinos.update(r["cliente"]["email"])
    tot = sum(r["qtd_viaveis_hoje"] for r in resultados)
    abaixo = [r["cliente"]["nome"] for r in resultados if r["viaveis_semana"] < r["cliente"]["meta_semanal"]]
    msg = EmailMessage()
    msg["Subject"] = f"Garimpo {hoje:%d/%m} — {tot} viáveis hoje" + (f" | abaixo da meta: {', '.join(abaixo)}" if abaixo else "")
    msg["From"] = em["de"]
    msg["To"] = ", ".join(sorted(destinos))
    msg.set_content("Relatório do garimpo diário em anexo (abra o resumo.html no navegador).")
    msg.add_alternative(arq.read_text(encoding="utf-8"), subtype="html")
    for csvf in arq.parent.glob("*.csv"):
        msg.add_attachment(csvf.read_bytes(), maintype="text", subtype="csv", filename=csvf.name)
    with smtplib.SMTP_SSL(em.get("smtp", "smtp.gmail.com"), int(em.get("porta", 465))) as s:
        s.login(em["de"], senha)
        s.send_message(msg)
    print("E-mail enviado para", msg["To"])


# ---------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv-dir", help="usar CSVs locais (Lista_imoveis_UF.csv) em vez de baixar")
    ap.add_argument("--cliente", help="rodar só este cliente (nome do arquivo sem .yaml)")
    ap.add_argument("--sem-detalhe", action="store_true", help="não abrir a página de cada imóvel")
    ap.add_argument("--data", help="forçar data AAAA-MM-DD (teste)")
    a = ap.parse_args()

    hoje = dt.date.fromisoformat(a.data) if a.data else dt.date.today()
    cfg = carregar_config()
    clientes = carregar_clientes(a.cliente)
    if not clientes:
        print("Nenhum cliente ativo em clientes/. Nada a fazer.")
        return 0

    PASTA_DADOS.mkdir(exist_ok=True)
    hist = carregar_json(ARQ_HISTORICO, {"clientes": {}})

    # 1) baixa cada UF uma única vez
    ufs = sorted({u.upper() for c in clientes for u in (c["ufs"] or [])})
    if not ufs:
        print("Cliente sem UF definida — defina 'ufs' no arquivo do cliente.")
        return 1
    imoveis, falhas = [], []
    for uf in ufs:
        try:
            if a.csv_dir:
                bruto = (Path(a.csv_dir) / f"Lista_imoveis_{uf}.csv").read_bytes()
            else:
                bruto = baixar(URL_LISTA.format(uf=uf))
                time.sleep(cfg["pausa_entre_requisicoes"])
            lidos = ler_csv_caixa(bruto, uf)
            print(f"{uf}: {len(lidos)} imóveis na lista da Caixa")
            if not lidos:
                falhas.append(f"{uf}: lista vazia ou formato mudou")
            imoveis += lidos
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{uf}: {e}")
            print("FALHA", uf, e)

    leiloeiros = carregar_leiloeiros()
    if not leiloeiros:
        falhas.append("relação de leiloeiros da Junta Comercial ausente (dados/leiloeiros_junta.csv): "
                      "registro do leiloeiro NÃO foi conferido")

    # 2) filtra por cliente
    cache_det, resultados = {}, []
    sem = semana(hoje)
    for c in clientes:
        hc = hist["clientes"].setdefault(c["slug"], {"vistos": {}, "viaveis_por_semana": {}})
        cortes, novos = {}, []
        for im in imoveis:
            mot = motivo_corte(im, c)
            if mot:
                if mot not in ("UF",):
                    cortes[mot] = cortes.get(mot, 0) + 1
                continue
            anterior = hc["vistos"].get(im["id"])
            # novo, ou preço caiu desde a última vez
            if anterior and (im["preco"] or 0) >= anterior.get("preco", 0):
                continue
            im = dict(im)
            im["calc"] = roi_estimado(im, c, cfg["custos"])
            im["viavel"] = im["calc"]["roi"] is not None and im["calc"]["roi"] >= c["roi_min"] / 100
            if c.get("capital_max") and (im["calc"].get("capital") or 0) > c["capital_max"]:
                im["viavel"] = False
                im["obs"] = f"custo total {brl(im['calc']['capital'])} passa do capital do cliente"
            if c.get("capital_min") and (im["calc"].get("capital") or 0) < c["capital_min"]:
                im["viavel"] = False
                im["obs"] = f"custo total {brl(im['calc']['capital'])} abaixo do capital mínimo do cliente"
            im["reducao_preco"] = bool(anterior)
            novos.append(im)
        novos.sort(key=lambda x: (not x["viavel"], -(x["calc"]["roi"] or -9)))
        novos = novos[: max(c["max_por_dia"], 1) * 3]  # limita o relatório

        if not a.sem_detalhe and not a.csv_dir:
            for im in [n for n in novos if n["viavel"]][: c["max_por_dia"]]:
                if im["id"] not in cache_det:
                    cache_det[im["id"]] = detalhe_caixa(im)
                    time.sleep(cfg["pausa_entre_requisicoes"])
                im["detalhe"] = cache_det[im["id"]]

        # exigências que só aparecem no detalhe
        for im in novos:
            det = im.get("detalhe") or {}
            if det.get("leiloeiro"):
                reg = leiloeiro_registrado(det["leiloeiro"], leiloeiros)
                det["leiloeiro_junta"] = reg
                if reg is False:
                    im["viavel"], im["obs"] = False, "leiloeiro não consta na relação da Junta Comercial"
            if det.get("ocupado") is True:
                # refaz a conta com desocupação e prazo extra
                im["calc"] = roi_estimado(im, c, cfg["custos"])
                im["viavel"] = im["calc"]["roi"] is not None and im["calc"]["roi"] >= c["roi_min"] / 100
                if not c["aceita_ocupado"]:
                    im["viavel"], im["obs"] = False, "ocupado (cliente não aceita)"
                elif c.get("capital_max") and (im["calc"].get("capital") or 0) > c["capital_max"]:
                    im["viavel"] = False
                    im["obs"] = "ocupado: com desocupação passa do capital do cliente"
            prox = proxima_data(det.get("datas_leilao"), hoje)
            if det.get("datas_leilao") and prox is None:
                im["viavel"], im["obs"] = False, "datas de leilão já passaram"
            elif prox and dias_uteis(hoje, prox) < cfg["dias_uteis_minimos"]:
                im["viavel"], im["obs"] = False, f"leilão em {prox:%d/%m}: sem prazo p/ análise (POP)"
            if c["exige_fgts"] and det.get("fgts") is False:
                im["viavel"] = False
            if c["exige_financiamento"] and det.get("financiamento") is False:
                im["viavel"] = False

        for im in novos:
            hc["vistos"][im["id"]] = {"preco": im["preco"], "data": hoje.isoformat(), "viavel": im["viavel"]}
        qtd_v = sum(1 for n in novos if n["viavel"])
        hc["viaveis_por_semana"][sem] = hc["viaveis_por_semana"].get(sem, 0) + qtd_v
        vs = hc["viaveis_por_semana"][sem]
        aviso = None
        if vs < c["meta_semanal"] and hoje.weekday() >= 3:
            aviso = (f"Funil abaixo da meta ({vs}/{c['meta_semanal']} viáveis na pré-triagem) na quinta/sexta: "
                     f"sem isso, a meta de {c['meta_participacao']} imóvel pronto para lance na semana fica em risco. "
                     "Ampliar cidades, faixa de preço ou tipos deste cliente.")
        dossies = []
        if c["pre_dossie"]:
            from dossie import gerar_pre_dossie
            pasta_d = PASTA_RELATORIOS / hoje.isoformat() / "dossies" / c["slug"]
            for im in [n for n in novos if n["viavel"]][: c["max_por_dia"]]:
                try:
                    dossies.append(gerar_pre_dossie(im, c, pasta_d, baixar_foto=not a.csv_dir))
                except Exception as e:  # noqa: BLE001
                    print("Falha no pré-dossiê", im["id"], e)
        resultados.append({"cliente": c, "novos": novos, "cortes": cortes, "dossies": dossies,
                           "qtd_viaveis_hoje": qtd_v, "viaveis_semana": vs, "aviso": aviso})
        print(f"{c['nome']}: {len(novos)} novos, {qtd_v} viáveis (semana {vs}/{c['meta_semanal']})")

    hist["ultima_execucao"] = hoje.isoformat()
    ARQ_HISTORICO.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    arq = gerar_relatorio(hoje, resultados, falhas)
    print("Relatório:", arq)
    try:
        enviar_email(cfg, arq, hoje, resultados)
    except Exception as e:  # noqa: BLE001
        print("Falha no e-mail:", e)
    return 0 if len(falhas) < len(ufs) else 2


if __name__ == "__main__":
    sys.exit(main())
