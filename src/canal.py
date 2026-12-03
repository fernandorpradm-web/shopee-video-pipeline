#!/usr/bin/env python3
"""
Publica as ofertas do dia no CANAL PUBLICO do Telegram.

Le produtos.json (Shopee) e produtos_ml.json (Mercado Livre) e posta
uma oferta por produto: foto + nome + preco (de/por) + link de afiliado.

Variaveis:
  TELEGRAM_BOT_TOKEN   o mesmo bot do pipeline (precisa ser ADMIN do canal)
  TELEGRAM_CANAL_ID    @nome_do_canal ou id numerico (-100...)

Sem TELEGRAM_CANAL_ID o script avisa e sai com codigo 0.
"""

import html
import json
import os
import time

import requests

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CANAL = os.environ.get("TELEGRAM_CANAL_ID", "").strip()

ARQUIVOS = ["produtos_ml.json", "produtos.json"]
LOJA = {"shopee": "Shopee", "mercadolivre": "Mercado Livre"}


def carregar(caminho):
    try:
        with open(caminho, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return []
    if isinstance(d, dict):
        d = d.get("produtos") or []
    return [p for p in d if isinstance(p, dict)]


def reais(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return ""
    return ("R$ %.2f" % v).replace(".", ",")


def preco_de(p):
    """Preco original: direto (ML) ou derivado do desconto (Shopee)."""
    if p.get("preco_original"):
        return p["preco_original"]
    try:
        d = float(p.get("desconto") or 0)
        if 0 < d < 90:
            return float(p.get("preco")) / (1 - d / 100.0)
    except (TypeError, ValueError):
        pass
    return None


def legenda(p):
    loja = LOJA.get(p.get("loja") or "shopee", "Shopee")
    titulo = str(p.get("titulo") or p.get("title") or "").strip()
    if len(titulo) > 110:
        titulo = titulo[:110].rsplit(" ", 1)[0] + "…"
    por = reais(p.get("preco"))
    de = preco_de(p)

    linhas = ["🏠 <b>%s</b>" % html.escape(titulo), ""]
    if de and float(de) > float(p.get("preco") or 0) + 0.5:
        linhas.append("De <s>%s</s> por <b>%s</b>" % (reais(de), por))
    elif por:
        linhas.append("Por <b>%s</b>" % por)
    extras = []
    if p.get("frete_gratis"):
        extras.append("frete grátis")
    if p.get("full"):
        extras.append("Full")
    try:
        if float(p.get("nota") or 0) >= 4.5:
            extras.append("nota %.1f" % float(p["nota"]))
    except (TypeError, ValueError):
        pass
    if extras:
        linhas.append("✅ " + " · ".join(extras))
    linhas += ["", "🛒 %s: %s" % (loja, html.escape(str(p.get("link") or ""))),
               "", "<i>Preço pode mudar a qualquer momento. Link de afiliado.</i>"]
    return "\n".join(linhas)[:1024]


def enviar(p):
    base = "https://api.telegram.org/bot%s/" % TOKEN
    dados = {"chat_id": CANAL, "caption": legenda(p), "parse_mode": "HTML"}
    foto = str(p.get("imagem") or p.get("image") or "")
    if foto.startswith("http"):
        r = requests.post(base + "sendPhoto", data=dict(dados, photo=foto),
                          timeout=60)
        if r.ok:
            return
        print("   sendPhoto falhou (%s), enviando texto" % r.status_code)
    r = requests.post(base + "sendMessage",
                      data={"chat_id": CANAL, "text": dados["caption"],
                            "parse_mode": "HTML"}, timeout=60)
    r.raise_for_status()


def main():
    if not TOKEN or not CANAL:
        print("TELEGRAM_CANAL_ID ausente — postagem no canal ignorada.")
        return
    produtos = []
    for arq in ARQUIVOS:
        produtos += carregar(arq)
    if not produtos:
        print("Nenhum produto para postar.")
        return
    ok = 0
    for p in produtos:
        if not p.get("link"):
            continue
        try:
            enviar(p)
            ok += 1
        except requests.RequestException as e:
            print("   falha ao postar %s: %s" % (p.get("id"), e))
        time.sleep(3)
    print("Canal: %d ofertas publicadas." % ok)


if __name__ == "__main__":
    main()
