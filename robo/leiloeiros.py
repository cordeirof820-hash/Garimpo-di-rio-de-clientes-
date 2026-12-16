"""
Coletor dos LEILOEIROS (sem IA, sem token): Mega Leilões e Portal Zuk (PR).
Gera o mesmo formato do coletor da Caixa (coletar_anuncios.js), com data do leilão,
para o radar.py usar. Os comparáveis do bairro vêm do Chaves na Mão (robo/comparaveis.js).

Uso: python robo/leiloeiros.py dados/anuncios/<data>_leiloeiros.json --cliente <slug>
"""
from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import garimpo as g
import bancos  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def baixar(url: str) -> str:
    for t in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            return urllib.request.urlopen(req, timeout=40).read().decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            time.sleep(3 * (t + 1))
    return ""


def limpo(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def tipo_de(txt: str) -> str | None:
    n = g.norm(txt)
    if "apart" in n or "cobertura" in n or "kitnet" in n or "studio" in n:
        return "Apartamento"
    if "casa" in n or "sobrado" in n:
        return "Casa"
    return None


def slug(txt: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", g.norm(txt)).strip("-")


# ------------------------------------------------------------------ Mega Leilões
def mega(uf: str = "pr", max_paginas: int = 40) -> list[dict]:
    out, vistos = [], set()
    for pg in range(1, max_paginas + 1):
        s = baixar(f"https://www.megaleiloes.com.br/imoveis/{uf}?pagina={pg}")
        cards = re.split(r'<div class="col-sm-6 col-md-4 col-lg-3" data-key="', s)[1:]
        novos = [c for c in cards if c.split('"', 1)[0] not in vistos]
        if not novos:          # sem página nova (o site repete a última)
            break
        cards = novos
        vistos.update(c.split('"', 1)[0] for c in cards)
        for c in cards:
            m = re.search(r'class="card-title" href="([^"?]+)[^"]*"[^>]*>([^<]+)</a>', c)
            if not m:
                continue
            link, titulo = m.group(1), html.unescape(m.group(2)).strip()
            tipo = tipo_de(titulo) or tipo_de(link)
            if not tipo:
                continue
            partes = [p.strip() for p in titulo.split(" - ")]
            cidade = html.unescape(re.search(r'class="card-locality"[^>]*>([^<,]+)', c).group(1)).strip() \
                if re.search(r'class="card-locality"', c) else (partes[-2] if len(partes) >= 3 else "")
            datas = re.findall(r"<b>([^<]+):</b>\s*(\d\d/\d\d/\d{4} às \d\d:\d\d)</span>\s*"
                               r'<span class="card-instance-value">R\$ ([\d.,]+)', c)
            precos = [g.num_br(v) for _, _, v in datas]
            area = re.search(r"([\d.,]+) ?m²", titulo)
            foto = re.search(r'data-bg="([^"]+)"', c)
            inst = re.search(r'card-instance-title"><a[^>]*>([^<]+)</a>', c)
            atual = datas[-1] if datas else None
            out.append({
                "chave": "mega-" + c.split('"', 1)[0], "uf": uf.upper(), "fonte": "Mega Leilões", "vendedor": "Mega Leilões",
                "tipo": tipo, "cidade": cidade.title() if cidade.isupper() else cidade,
                "bairro": partes[1] if len(partes) >= 4 else "", "titulo": titulo, "endereco": "",
                "modalidade": (inst.group(1).strip() if inst else "Leilão"),
                "preco": min(precos) if precos else g.num_br(re.search(r'card-price">R\$ ([\d.,]+)', c).group(1)),
                "data_leilao": "; ".join(f"{r}: {d}" for r, d, _ in datas) if datas else None,
                "area": g.num_br(area.group(1)) if area else None, "area_maior": None, "quartos": None,
                "vagas": None, "regra_condominio": "", "gravame": False, "ocupado": None,
                "descricao": "", "foto": foto.group(1) if foto else None, "link": link, "link_caixa": None,
                "id_caixa": None, "comparaveis": [],
            })
        time.sleep(1)
    return out


# ------------------------------------------------------------------- Portal Zuk
def zuk(cidades: list[tuple[str, str]]) -> list[dict]:
    out = []
    for uf, cid in cidades:
        s = baixar(f"https://www.portalzuk.com.br/leilao-de-imoveis/c/todos-imoveis/{uf}/regiao/{slug(cid)}")
        for c in s.split('<div class="card-property card_lotes_div"')[1:]:
            m = re.search(r'href="(https://www.portalzuk.com.br/imovel/[a-z]{2}/[^"]+)"[^>]*?title="([^"]*)"', c, re.S)
            tp = re.search(r'card-property-price-lote">([^<]+)<', c)
            if not m or not tp:
                continue
            tipo = tipo_de(tp.group(1))
            if not tipo:
                continue
            addr = re.search(r"</a> - ([^<]+)</span>\s*<span[^>]*>([^<]+)</span>", c)
            precos = re.findall(r'card-property-price-label"?[^>]*>\s*([^<]+?)\s*</span>\s*'
                                r'<span class="card-property-price-value">R\$\s*([\d.,]+)'
                                r'.*?card-property-price-data">\s*(\d\d/\d\d/\d{4} às \d\d:\d\d)', c, re.S)
            valor = re.search(r"(?:Valor|Lance inicial)\s*</span>\s*<span[^>]*>R\$\s*([\d.,]+)", c)
            area = re.search(r'card-property-info-label">([\d.,]+)m²', c)
            foto = re.search(r'<img src="([^"]+)"', c)
            vend = re.search(r"- ([^-|]+?) \| Z\d+", m.group(2))
            ps = [g.num_br(v) for _, v, _ in precos] or ([g.num_br(valor.group(1))] if valor else [])
            out.append({
                "chave": "zuk-" + m.group(1).rsplit("/", 1)[-1], "uf": uf.upper(), "fonte": "Portal Zuk",
                "vendedor": "Portal Zuk" + (f" ({vend.group(1).strip()})" if vend else ""),
                "tipo": tipo, "cidade": cid, "bairro": addr.group(1).strip() if addr else "",
                "titulo": html.unescape(m.group(2)).strip(), "endereco": limpo(addr.group(2)) if addr else "",
                "modalidade": "Leilão" if precos else "Venda direta",
                "preco": min(ps) if ps else None,
                "data_leilao": "; ".join(f"{lbl}: {d}" for lbl, _, d in precos) if precos else None,
                "area": g.num_br(area.group(1)) if area else None, "area_maior": None, "quartos": None,
                "vagas": None, "regra_condominio": "", "gravame": False,
                "ocupado": True if "Ocupado" in c else (False if "Desocupado" in c else None),
                "descricao": "", "foto": foto.group(1) if foto else None, "link": m.group(1),
                "link_caixa": None, "id_caixa": None, "comparaveis": [],
            })
        time.sleep(1)
    return out


def zuk_detalhe(i: dict) -> None:
    """Completa área, ocupação, quartos e descrição pela página do lote (Zuk)."""
    s = baixar(i["link"])
    t = limpo(re.sub(r"<script.*?</script>", "", s, flags=re.S))
    priv = re.search(r"Metragem privativa ([\d.,]+) ?m²", t)
    tot = re.search(r"Metragem (?:total|construída) ([\d.,]+) ?m²", t)
    terr = re.search(r"(?:Metragem do )?[Tt]erreno ([\d.,]+) ?m²", t)
    if priv or tot:
        i["area"] = g.num_br((priv or tot).group(1))
    if terr:
        i["area_maior"] = g.num_br(terr.group(1))
    vg = re.search(r"Vagas (\d+)", t)
    if vg:
        i["vagas"] = int(vg.group(1))
    if "Imóvel ocupado" in t or "encontra-se ocupado" in t:
        i["ocupado"] = True
    elif "Imóvel desocupado" in t or "encontra-se desocupado" in t:
        i["ocupado"] = False
    d = re.search(r"Descrição do imóvel (.{20,600}?)(?: Saiba mais| Documentos| Matrícula|$)", t)
    if d:
        i["descricao"] = d.group(1).strip()[:350]
        q = re.search(r"(\d) (?:dormit|quarto)", g.norm(d.group(1)))
        if q:
            i["quartos"] = int(q.group(1))
        if re.search(r"condom", g.norm(d.group(1))):
            i["regra_condominio"] = i.get("regra_condominio") or "condomínio: conferir no edital"
    time.sleep(1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("saida")
    ap.add_argument("--cliente")
    a = ap.parse_args()
    clientes = [c for c in g.carregar_clientes(a.cliente) if c.get("ativo", True) and not c["slug"].startswith("exemplo")]
    # (uf, cidade) de cada cliente: a UF vem do campo ufs do cliente (PR, SC...)
    pares = sorted({((c.get("ufs") or ["PR"])[0].lower(), x) for c in clientes for x in c["cidades"]})
    cidades = [x for _, x in pares]
    alvo = {(uf.upper(), g.norm(x)) for uf, x in pares}
    ufs = {u.upper() for u, _ in pares}
    brutos = [i for uf in sorted({u for u, _ in pares}) for i in mega(uf)] + zuk(pares)
    # leiloeiros de bancos (Frazão, Biasi) e Topo Leilões (Curitiba): ver robo/bancos.py e robo/topo.js
    for nome, f in (("Frazão", bancos.frazao), ("Biasi", bancos.biasi)):
        try:
            brutos += f(ufs)
        except Exception as e:  # noqa: BLE001  (um site fora do ar não derruba o garimpo)
            print(f"  aviso: {nome} falhou ({e})", file=sys.stderr)
    topo = Path(a.saida).with_suffix(".topo.json")
    topo.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["node", str(Path(__file__).with_name("topo.js")), str(topo),
                    *sorted({f"{uf.upper()}:{g.norm(x).replace(' ', '-')}" for uf, x in pares})], check=False)
    if topo.exists():
        brutos += json.loads(topo.read_text(encoding="utf-8"))
        topo.unlink()
    unicos = {i["chave"]: i for i in brutos}
    itens = [i for i in unicos.values() if (i["uf"], g.norm(i["cidade"])) in alvo and i.get("preco")]
    for i in itens:
        if i["fonte"] == "Portal Zuk":
            zuk_detalhe(i)
    # comparáveis: anúncios comuns do mesmo bairro (Chaves na Mão), pelo robô em node
    pedidos = []
    for i in itens:
        base = f"https://www.chavesnamao.com.br/{'casas' if i['tipo'] == 'Casa' else 'apartamentos'}-a-venda/{i['uf'].lower()}-{slug(i['cidade'])}/"
        if i["bairro"]:       # regra do escritório: comparáveis só do MESMO bairro
            pedidos.append({"chave": i["chave"], "urls": [base + slug(i["bairro"]) + "/"]})
    tmp = Path(a.saida).with_suffix(".pedidos.json")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(pedidos), encoding="utf-8")
    res = tmp.with_suffix(".comps.json")
    subprocess.run(["node", str(Path(__file__).with_name("comparaveis.js")), str(tmp), str(res)], check=False)
    comps = json.loads(res.read_text(encoding="utf-8")) if res.exists() else {}
    for i in itens:
        marca = f"{i['uf'].lower()}-{slug(i['cidade'])}-{slug(i['bairro'])}-" if i["bairro"] else None
        i["comparaveis"] = [x for x in comps.get(i["chave"], []) if marca and marca in x["link"]]
    tmp.unlink(missing_ok=True)
    res.unlink(missing_ok=True)
    Path(a.saida).write_text(json.dumps({"imoveis": itens, "cidades": cidades}, ensure_ascii=False, indent=1),
                             encoding="utf-8")
    print(f"OK: {len(itens)} imóveis de leiloeiros nas cidades dos clientes -> {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
