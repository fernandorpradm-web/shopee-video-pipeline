#!/usr/bin/env python3
"""
Gera videos.json com os videos do dia publicados como asset de Release.

O agendamento no Metricool (YouTube Shorts, TikTok, Reels) le este arquivo
e usa as URLs publicas dos videos.

Uso (no workflow, depois do gh release create):
  python src/manifesto.py --tag videos-20261204-1000
"""

import argparse
import json
import os
from datetime import datetime, timezone

REPO = os.environ.get("GITHUB_REPOSITORY", "fernandorpradm-web/shopee-video-pipeline")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()

    try:
        with open("produtos.json", encoding="utf-8-sig") as f:
            produtos = json.load(f)
    except (OSError, ValueError):
        produtos = []

    videos = []
    for p in produtos if isinstance(produtos, list) else []:
        pid = str(p.get("id") or "")
        if not pid or not os.path.exists(os.path.join("saida", pid + ".mp4")):
            continue
        videos.append({
            "id": pid,
            "loja": p.get("loja", "shopee"),
            "titulo": p.get("titulo"),
            "texto_tela": p.get("texto_tela"),
            "roteiro": p.get("script"),
            "preco": p.get("preco"),
            "desconto": p.get("desconto"),
            "nota": p.get("nota"),
            "keyword": p.get("keyword"),
            "imagem": p.get("imagem"),
            "link_video": p.get("link_video") or p.get("link"),
            "link_pinterest": p.get("link_pinterest") or p.get("link"),
            "video_url": "https://github.com/%s/releases/download/%s/%s.mp4"
                         % (REPO, a.tag, pid),
        })

    with open("videos.json", "w", encoding="utf-8") as f:
        json.dump({"gerado_em": datetime.now(timezone.utc).isoformat(),
                   "tag": a.tag, "videos": videos}, f, ensure_ascii=False, indent=2)
    print("videos.json: %d videos" % len(videos))


if __name__ == "__main__":
    main()
