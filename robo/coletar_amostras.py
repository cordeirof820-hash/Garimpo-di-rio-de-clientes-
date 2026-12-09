#!/usr/bin/env python3
"""Baixa a página inicial de cada fonte e a página de leiloeiros da JUCEPAR e guarda em
dados/amostras/ — serve para montar os leitores de cada site. Não usa IA."""
import re, sys, time, urllib.request
from pathlib import Path
import yaml

RAIZ = Path(__file__).resolve().parent.parent
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
EXTRAS = {
    "jucepar": "https://www.juntacomercial.pr.gov.br/Pagina/Leiloeiros",
    "jucepar-busca": "https://www.google.com/search?q=site%3Ajuntacomercial.pr.gov.br+leiloeiros",
}

def main():
    cfg = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    alvo = {re.sub(r"[^a-z0-9]+", "-", f["nome"].lower()).strip("-"): f["site"] for f in cfg.get("fontes", [])}
    alvo.update(EXTRAS)
    pasta = RAIZ / "dados" / "amostras"
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, url in alvo.items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pt-BR"})
            with urllib.request.urlopen(req, timeout=40) as r:
                corpo = r.read()
            (pasta / f"{nome}.html").write_bytes(corpo)
            print(f"OK   {nome}: {len(corpo)} bytes")
        except Exception as e:  # noqa: BLE001
            print(f"FALHA {nome}: {e}")
        time.sleep(2)

if __name__ == "__main__":
    sys.exit(main())
