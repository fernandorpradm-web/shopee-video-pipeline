#!/usr/bin/env python3
"""
Minerador Mercado Livre — Casa e Cozinha (API oficial).

Fluxo:
  keywords -> /sites/MLB/domain_discovery/search (categoria folha)
           -> /highlights/MLB/category/{id} (top 20 mais vendidos)
           -> /products/{id} ou /items?ids= (nome, preco, foto, link)
           -> link de afiliado com a sua etiqueta (matt_word / matt_tool)

Credenciais (GitHub Secrets):
  ML_CLIENT_ID, ML_CLIENT_SECRET   app criado em developers.mercadolivre.com.br
  ML_REFRESH_TOKEN                 opcional, so se client_credentials nao for aceito

Sem credenciais o script avisa e sai com codigo 0 (nao quebra o pipeline).

Uso:
  python src/minerador_ml.py --qtd 3
  python src/minerador_ml.py --seco
"""

import argparse
import json
import os
import sys
import time
from datetime import date, timedelta
from urllib.parse import urlsplit, urlunsplit

import requests

API = "https://api.mercadolibre.com"
SITE = "MLB"

CLIENT_ID = os.environ.get("ML_CLIENT_ID", "").strip()
CLIENT_SECRET = os.environ.get("ML_CLIENT_SECRET", "").strip()
REFRESH_TOKEN = os.environ.get("ML_REFRESH_TOKEN", "").strip()

# Etiqueta de afiliado (vem do link gerado no Portal do Afiliado).
MATT_WORD = os.environ.get("ML_MATT_WORD", "mamamiseller").strip()
MATT_TOOL = os.environ.get("ML_MATT_TOOL", "26976286").strip()

KEYWORDS = [
    "escorredor de louça", "organizador de pia", "potes herméticos",
    "porta temperos", "organizador de geladeira", "air fryer",
    "acessórios air fryer", "jogo de facas", "tábua de corte",
    "mixer de mão", "processador de alimentos", "panela antiaderente",
    "garrafa térmica", "lixeira cozinha", "mop giratório",
    "organizador de armário", "caixa organizadora", "varal de chão",
    "aspirador vertical", "jogo de toalhas",
]

MIN_PRECO = 20.0
MAX_PRECO = 200.0
QTD_DEFAULT = 3
JANELA_DIAS = 10

HIST = "historico_ml.json"
SAIDA = "produtos_ml.json"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
class ML:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers["Accept"] = "application/json"
        self.token = ""

    def autenticar(self):
        tentativas = [("client_credentials", {})]
        if REFRESH_TOKEN:
            tentativas.append(("refresh_token", {"refresh_token": REFRESH_TOKEN}))
        ultimo = ""
        for grant, extra in tentativas:
            dados = {"grant_type": grant, "client_id": CLIENT_ID,
                     "client_secret": CLIENT_SECRET}
            dados.update(extra)
            r = self.s.post(API + "/oauth/token", data=dados, timeout=30)
            if r.ok and r.json().get("access_token"):
                self.token = r.json()["access_token"]
                self.s.headers["Authorization"] = "Bearer " + self.token
                print("Autenticado no Mercado Livre (%s)." % grant)
                novo = r.json().get("refresh_token")
                if grant == "refresh_token" and novo and novo != REFRESH_TOKEN:
                    print("AVISO: o ML devolveu um refresh_token novo. Atualize o "
                          "secret ML_REFRESH_TOKEN se o proximo run falhar.")
                return
            ultimo = "%s -> HTTP %s %s" % (grant, r.status_code, r.text[:200])
        raise RuntimeError("Falha na autenticacao do ML: " + ultimo)

    def get(self, caminho, **params):
        for i in range(3):
            r = self.s.get(API + caminho, params=params, timeout=30)
            if r.status_code == 429 and i < 2:
                time.sleep(3 * (i + 1))
                continue
            if not r.ok:
                raise RuntimeError("GET %s -> HTTP %s %s"
                                   % (caminho, r.status_code, r.text[:160]))
            return r.json()
        raise RuntimeError("GET %s: rate limit" % caminho)


# ---------------------------------------------------------------------------
# MINERACAO
# ---------------------------------------------------------------------------
def categorias(ml):
    """keyword -> categoria folha via domain_discovery."""
    out = {}
    for k in KEYWORDS:
        try:
            res = ml.get("/sites/%s/domain_discovery/search" % SITE, q=k, limit=2)
        except RuntimeError as e:
            print("  categoria '%s': %s" % (k, e))
            continue
        for c in res or []:
            cid = c.get("category_id")
            if cid and cid not in out:
                out[cid] = k
        time.sleep(0.2)
    return out


def destaques(ml, cid):
    try:
        res = ml.get("/highlights/%s/category/%s" % (SITE, cid))
    except RuntimeError as e:
        print("  highlights %s: %s" % (cid, e))
        return []
    return res.get("content") or []


def detalhar_produto(ml, pid):
    d = ml.get("/products/%s" % pid)
    bbw = d.get("buy_box_winner") or {}
    preco = bbw.get("price")
    original = bbw.get("original_price")
    fotos = d.get("pictures") or []
    return {
        "id": pid,
        "titulo": d.get("name") or "",
        "preco": preco,
        "preco_original": original,
        "imagem": (fotos[0].get("url") if fotos else "") or "",
        "url": d.get("permalink") or "https://www.mercadolivre.com.br/p/%s" % pid,
        "frete_gratis": ((bbw.get("shipping") or {}).get("free_shipping")),
        "full": ((bbw.get("shipping") or {}).get("logistic_type") == "fulfillment"),
    }


def detalhar_itens(ml, ids):
    out = []
    for i in range(0, len(ids), 20):
        bloco = ml.get("/items", ids=",".join(ids[i:i + 20]),
                       attributes="id,title,price,original_price,permalink,"
                                  "thumbnail,pictures,shipping,status")
        for e in bloco or []:
            b = e.get("body") or {}
            if e.get("code") != 200 or b.get("status") != "active":
                continue
            fotos = b.get("pictures") or []
            out.append({
                "id": b.get("id"),
                "titulo": b.get("title") or "",
                "preco": b.get("price"),
                "preco_original": b.get("original_price"),
                "imagem": (fotos[0].get("secure_url") or fotos[0].get("url"))
                          if fotos else (b.get("thumbnail") or ""),
                "url": b.get("permalink") or "",
                "frete_gratis": (b.get("shipping") or {}).get("free_shipping"),
                "full": (b.get("shipping") or {}).get("logistic_type") == "fulfillment",
            })
    return out


def link_afiliado(url):
    """URL do produto limpa + etiqueta de afiliado."""
    if not url:
        return ""
    p = urlsplit(url)
    limpa = urlunsplit((p.scheme or "https", p.netloc, p.path, "", ""))
    if not MATT_WORD or not MATT_TOOL:
        return limpa
    return "%s?matt_word=%s&matt_tool=%s" % (limpa, MATT_WORD, MATT_TOOL)


def desconto(p):
    try:
        a, b = float(p.get("preco") or 0), float(p.get("preco_original") or 0)
    except (TypeError, ValueError):
        return 0.0
    return round((1 - a / b) * 100, 1) if b > a > 0 else 0.0


def pontuar(p):
    """Posicao no ranking pesa mais; desconto, frete e Full ajudam."""
    pos = int(p.get("_posicao") or 20)
    return round((21 - pos) * 2 + min(desconto(p), 60) * 0.3
                 + (4 if p.get("frete_gratis") else 0)
                 + (3 if p.get("full") else 0), 2)


# ---------------------------------------------------------------------------
# HISTORICO
# ---------------------------------------------------------------------------
def ler_hist():
    try:
        with open(HIST, encoding="utf-8") as f:
            return (json.load(f) or {}).get("produtos") or {}
    except (OSError, ValueError):
        return {}


def salvar_hist(hist, novos):
    hoje = date.today()
    corte = hoje - timedelta(days=JANELA_DIAS)
    reg = {k: v for k, v in hist.items() if v > corte.isoformat()}
    for n in novos:
        reg[str(n)] = hoje.isoformat()
    with open(HIST, "w", encoding="utf-8") as f:
        json.dump({"atualizado": hoje.isoformat(), "janela_dias": JANELA_DIAS,
                   "produtos": reg}, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def limpar_saida():
    """Evita repostar ofertas velhas quando o ML nao roda."""
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump([], f)


def main():
    ap = argparse.ArgumentParser(description="Minerador Mercado Livre")
    ap.add_argument("--qtd", type=int, default=QTD_DEFAULT)
    ap.add_argument("--seco", action="store_true")
    a = ap.parse_args()

    if not CLIENT_ID or not CLIENT_SECRET:
        print("ML_CLIENT_ID / ML_CLIENT_SECRET ausentes — minerador ML ignorado.")
        if not a.seco:
            limpar_saida()
        return

    ml = ML()
    try:
        ml.autenticar()
    except RuntimeError as e:
        print(e)
        print("Minerador ML ignorado neste run.")
        if not a.seco:
            limpar_saida()
        return

    cats = categorias(ml)
    print("Categorias encontradas: %d" % len(cats))

    produtos_ids, itens_ids, posicao = [], [], {}
    for cid in cats:
        for e in destaques(ml, cid):
            eid, tipo = e.get("id"), e.get("type")
            if not eid or eid in posicao:
                continue
            posicao[eid] = e.get("position") or 20
            if tipo == "PRODUCT":
                produtos_ids.append(eid)
            elif tipo == "ITEM":
                itens_ids.append(eid)
        time.sleep(0.2)
    print("Destaques: %d catalogo + %d anuncios" % (len(produtos_ids), len(itens_ids)))

    hist = ler_hist()
    corte = (date.today() - timedelta(days=JANELA_DIAS)).isoformat()
    bloqueados = {k for k, v in hist.items() if v > corte}

    candidatos = []
    for pid in produtos_ids:
        if pid in bloqueados:
            continue
        try:
            candidatos.append(detalhar_produto(ml, pid))
        except RuntimeError as e:
            print("  produto %s: %s" % (pid, e))
        time.sleep(0.15)
    try:
        candidatos += detalhar_itens(ml, [i for i in itens_ids if i not in bloqueados])
    except RuntimeError as e:
        print("  itens: %s" % e)

    elegiveis = []
    for p in candidatos:
        try:
            preco = float(p.get("preco") or 0)
        except (TypeError, ValueError):
            continue
        if not (MIN_PRECO <= preco <= MAX_PRECO) or not p.get("url"):
            continue
        p["_posicao"] = posicao.get(p["id"], 20)
        p["_score"] = pontuar(p)
        elegiveis.append(p)

    elegiveis.sort(key=lambda x: x["_score"], reverse=True)
    escolhidos = elegiveis[:max(1, min(a.qtd, 5))]
    print("Candidatos: %d | elegiveis: %d | escolhidos: %d"
          % (len(candidatos), len(elegiveis), len(escolhidos)))

    saida = []
    for p in escolhidos:
        link = link_afiliado(p["url"])
        saida.append({
            "id": p["id"],
            "loja": "mercadolivre",
            "titulo": p["titulo"],
            "preco": p["preco"],
            "preco_original": p.get("preco_original"),
            "desconto": desconto(p),
            "frete_gratis": bool(p.get("frete_gratis")),
            "full": bool(p.get("full")),
            "imagem": p["imagem"],
            "link": link,
            "posicao_ranking": p["_posicao"],
            "score": p["_score"],
        })

    if a.seco:
        print(json.dumps(saida, ensure_ascii=False, indent=2))
        return

    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=2)
    salvar_hist(hist, [x["id"] for x in saida])
    for x in saida:
        print("  · R$ %s | %s | %s" % (x["preco"], x["titulo"][:50], x["link"]))


if __name__ == "__main__":
    main()
