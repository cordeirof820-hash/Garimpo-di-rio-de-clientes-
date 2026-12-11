#!/usr/bin/env python3
"""Busca e baixa vídeos reais do banco gratuito Pexels (uso comercial liberado, sem atribuição obrigatória).

Uso:
    python banco_videos.py "family keys new home" --orientacao portrait --qtd 2 --saida pasta/
    -> imprime os caminhos dos .mp4 baixados (um por linha) e grava creditos.txt na pasta.

Chave da API: no ambiente em nuvem, o proxy injeta a chave salva para api.pexels.com. Em outro computador,
defina PEXELS_API_KEY. Busque em inglês: o acervo responde muito melhor.
"""
import argparse
import json
import os
import ssl
import sys
import urllib.parse
import urllib.request

API = ["https://api.pexels.com/v1/videos/search", "https://api.pexels.com/videos/search"]


def contexto_ssl():
    ca = "/root/.ccr/ca-bundle.crt"
    return ssl.create_default_context(cafile=ca) if os.path.exists(ca) else ssl.create_default_context()


def pedir(url, binario=False):
    req = urllib.request.Request(url, headers={"User-Agent": "video-anuncio/1.0"})
    chave = os.environ.get("PEXELS_API_KEY")
    if chave and "api.pexels.com" in url:
        req.add_header("Authorization", chave)
    with urllib.request.urlopen(req, context=contexto_ssl(), timeout=60) as r:
        dados = r.read()
    return dados if binario else json.loads(dados)


def buscar(consulta, orientacao, por_pagina=15):
    params = urllib.parse.urlencode({"query": consulta, "orientation": orientacao, "per_page": por_pagina,
                                     "size": "medium"})
    erro = None
    for base in API:
        try:
            return pedir(f"{base}?{params}").get("videos", [])
        except Exception as e:  # tenta o endereço antigo/novo
            erro = e
    raise RuntimeError(f"falha ao buscar no Pexels: {erro}")


def melhor_arquivo(video, orientacao):
    arquivos = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4" and f.get("width")]
    alvo = 1080  # lado menor desejado
    def nota(f):
        menor = min(f["width"], f["height"])
        retrato = f["height"] > f["width"]
        ok_orient = (retrato and orientacao == "portrait") or (not retrato and orientacao != "portrait")
        return (0 if ok_orient else 1, abs(menor - alvo) if menor >= 720 else 5000 + (720 - menor))
    return sorted(arquivos, key=nota)[0] if arquivos else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("consulta")
    ap.add_argument("--orientacao", default="portrait", choices=["portrait", "landscape", "square"])
    ap.add_argument("--qtd", type=int, default=2)
    ap.add_argument("--min-seg", type=float, default=4)
    ap.add_argument("--pular", type=int, default=0, help="pula os N primeiros resultados (variar entre vídeos)")
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    videos = [v for v in buscar(a.consulta, a.orientacao) if v.get("duration", 0) >= a.min_seg][a.pular:]
    baixados = []
    for v in videos:
        if len(baixados) >= a.qtd:
            break
        arq = melhor_arquivo(v, a.orientacao)
        if not arq:
            continue
        destino = os.path.join(a.saida, f"pexels-{v['id']}.mp4")
        if not os.path.exists(destino):
            with open(destino, "wb") as fh:
                fh.write(pedir(arq["link"], binario=True))
        baixados.append(destino)
        with open(os.path.join(a.saida, "creditos.txt"), "a", encoding="utf-8") as fh:
            fh.write(f"{os.path.basename(destino)}: {v.get('user', {}).get('name', '?')} — {v.get('url', '')}\n")
    if not baixados:
        sys.exit(f"nenhum vídeo encontrado para: {a.consulta}")
    print("\n".join(baixados))


if __name__ == "__main__":
    main()
