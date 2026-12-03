#!/usr/bin/env python3
"""
Relatorio diario de vendas Shopee (conversionReport) por origem do link.

Agrupa pedidos e comissao pelo utm_content (subIds: "canal-casa-d1204",
"video-...", "pinterest-...") e manda o resumo para o seu chat do Telegram.

Uso:
  python src/vendas.py            # ultimos 7 dias
  python src/vendas.py --dias 30
"""

import argparse
import hashlib
import json
import os
import sys
import time
from collections import defaultdict

import requests

ENDPOINT = "https://open-api.affiliate.shopee.com.br/graphql"
APP_ID = os.environ.get("SHOPEE_APP_ID", "").strip()
SECRET = os.environ.get("SHOPEE_APP_SECRET", "").strip()
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

# Do mais completo ao minimo: o schema varia e a API nao aceita introspeccao.
CAMPOS = [
    "purchaseTime utmContent totalCommission netCommission "
    "orders { orderStatus items { itemName itemPrice qty itemTotalCommission } }",
    "purchaseTime utmContent totalCommission "
    "orders { orderStatus items { itemName itemTotalCommission } }",
    "purchaseTime utmContent totalCommission",
]


def gql(query):
    payload = json.dumps({"query": query}, separators=(",", ":"))
    ts = str(int(time.time()))
    sig = hashlib.sha256((APP_ID + ts + payload + SECRET).encode()).hexdigest()
    r = requests.post(ENDPOINT, data=payload.encode(), timeout=60, headers={
        "Content-Type": "application/json",
        "Authorization": "SHA256 Credential=%s, Timestamp=%s, Signature=%s"
                         % (APP_ID, ts, sig)})
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(str(body["errors"][0].get("message"))[:200])
    return body.get("data") or {}


def buscar(inicio, fim):
    ultimo = None
    for campos in CAMPOS:
        nodes, scroll = [], ""
        try:
            for _ in range(20):
                extra = ', scrollId: "%s"' % scroll if scroll else ""
                q = ("{ conversionReport(purchaseTimeStart: %d, purchaseTimeEnd: %d, "
                     "limit: 500%s) { nodes { %s } pageInfo { hasNextPage scrollId } } }"
                     % (inicio, fim, extra, campos))
                bloco = gql(q).get("conversionReport") or {}
                nodes += bloco.get("nodes") or []
                info = bloco.get("pageInfo") or {}
                scroll = info.get("scrollId") or ""
                if not info.get("hasNextPage") or not scroll:
                    break
            return nodes
        except (RuntimeError, ValueError) as e:
            ultimo = e
            continue
    raise RuntimeError("conversionReport falhou: %s" % ultimo)


def origem(utm):
    u = str(utm or "").strip("-").lower()
    if not u:
        return "sem subId (links antigos/vitrine)"
    return u.split("-")[0]


def reais(v):
    try:
        return ("R$ %.2f" % float(v)).replace(".", ",")
    except (TypeError, ValueError):
        return "R$ 0,00"


def resumo(nodes, dias):
    por = defaultdict(lambda: {"pedidos": 0, "comissao": 0.0})
    itens = defaultdict(int)
    for n in nodes:
        o = origem(n.get("utmContent"))
        por[o]["pedidos"] += 1
        try:
            por[o]["comissao"] += float(n.get("totalCommission") or 0)
        except (TypeError, ValueError):
            pass
        for od in n.get("orders") or []:
            for it in od.get("items") or []:
                itens[str(it.get("itemName"))[:45]] += int(it.get("qty") or 1)

    total_p = sum(v["pedidos"] for v in por.values())
    total_c = sum(v["comissao"] for v in por.values())
    linhas = ["📊 Vendas Shopee — últimos %d dias" % dias,
              "Pedidos: %d | Comissão: %s" % (total_p, reais(total_c)), ""]
    for o, v in sorted(por.items(), key=lambda x: -x[1]["comissao"]):
        linhas.append("• %s: %d pedidos, %s" % (o, v["pedidos"], reais(v["comissao"])))
    if itens:
        linhas += ["", "Mais vendidos:"]
        for nome, q in sorted(itens.items(), key=lambda x: -x[1])[:5]:
            linhas.append("• %s (%d)" % (nome, q))
    if not nodes:
        linhas.append("Nenhuma venda no período. Cliques aparecem só no painel da Shopee.")
    return "\n".join(linhas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=7)
    a = ap.parse_args()
    if not APP_ID or not SECRET:
        sys.exit("Faltam SHOPEE_APP_ID / SHOPEE_APP_SECRET")

    fim = int(time.time())
    inicio = fim - a.dias * 86400
    nodes = buscar(inicio, fim)
    texto = resumo(nodes, a.dias)
    print(texto)

    if TG_TOKEN and TG_CHAT:
        requests.post("https://api.telegram.org/bot%s/sendMessage" % TG_TOKEN,
                      data={"chat_id": TG_CHAT, "text": texto}, timeout=30)


if __name__ == "__main__":
    main()
