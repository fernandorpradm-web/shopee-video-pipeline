#!/usr/bin/env python3
"""
Formato POV (problema -> solucao) para os videos de achadinho.

Para cada keyword do minerador ha:
  - pov:   texto grande dos primeiros segundos ("POV: ...")
  - dor:   primeira frase falada (a dor que o produto resolve)
  - busca: termos em ingles para buscar um video real no Pexels

O video do Pexels mostra o PROBLEMA (pia bagunçada, faxina, etc.), nunca o
produto — assim nao fingimos que alguem usou o item. Licenca Pexels: uso
comercial gratuito, sem atribuicao obrigatoria.

Fontes (gratis, uso comercial liberado): Pixabay (PIXABAY_API_KEY) e, se
houver, Pexels (PEXELS_API_KEY). Sem nenhuma chave, buscar_broll() devolve
None e o video sai no formato antigo.
"""

import hashlib
import json
import os
from datetime import date

import requests

GRUPOS = [
    {
        "kws": ("pia", "louça", "detergente", "esponja", "dispenser de sabão"),
        "pov": "POV: sua pia vivia bagunçada",
        "dor": "Sua pia vive bagunçada?",
        "busca": ["messy kitchen sink", "washing dishes kitchen sink", "dirty dishes sink"],
    },
    {
        "kws": ("geladeira", "potes", "marmita", "porta frios", "vedador"),
        "pov": "POV: sua geladeira era um caos",
        "dor": "Geladeira sempre desorganizada?",
        "busca": ["opening refrigerator food", "refrigerator food containers", "leftover food container"],
    },
    {
        "kws": ("temperos", "gaveta", "armário", "cesto", "caixa organizadora",
                "prateleira", "gancho", "sapateira", "cabide"),
        "pov": "POV: você abre o armário e não acha nada",
        "dor": "Nunca acha nada no armário?",
        "busca": ["messy closet", "cluttered drawer", "organizing shelves home"],
    },
    {
        "kws": ("fatiador", "ralador", "processador", "mixer", "tábua", "utensílios", "abridor"),
        "pov": "POV: picando tudo na mão de novo",
        "dor": "Cansado de picar tudo na mão?",
        "busca": ["chopping vegetables kitchen", "cutting vegetables cutting board", "cooking at home kitchen"],
    },
    {
        "kws": ("porta pão", "pão"),
        "pov": "POV: o pão ficou duro de novo",
        "dor": "Seu pão endurece rápido?",
        "busca": ["fresh bread kitchen", "slicing bread kitchen", "bread breakfast table"],
    },
    {
        "kws": ("air fryer",),
        "pov": "POV: esfregando a air fryer de novo",
        "dor": "Cansado de esfregar a air fryer?",
        "busca": ["air fryer cooking", "cooking fries kitchen", "kitchen cooking home"],
    },
    {
        "kws": ("mop", "rodo", "escova limpeza", "aspirador", "lixeira"),
        "pov": "POV: dia de faxina que não acaba",
        "dor": "Faxina que nunca acaba?",
        "busca": ["cleaning floor home", "house cleaning mop", "cleaning kitchen counter"],
    },
    {
        "kws": ("varal",),
        "pov": "POV: roupa espalhada pela casa toda",
        "dor": "Sem lugar pra secar roupa?",
        "busca": ["laundry drying clothes", "hanging laundry home", "laundry basket"],
    },
    {
        "kws": ("garrafa térmica",),
        "pov": "POV: seu café esfriou de novo",
        "dor": "Seu café esfria rápido?",
        "busca": ["pouring coffee morning", "coffee cup kitchen", "making coffee home"],
    },
    {
        "kws": ("led", "luminária", "tomada"),
        "pov": "POV: deixando o cantinho mais aconchegante",
        "dor": "Quer deixar a casa mais aconchegante?",
        "busca": ["cozy room lights", "led lights bedroom", "cozy living room evening"],
    },
]

PADRAO = {
    "pov": "POV: arrumando a casa no domingo",
    "dor": "Olha esse achadinho de casa.",
    "busca": ["tidy home kitchen", "home organization", "cozy kitchen"],
}

CACHE = os.path.join("saida", "broll")


def grupo(keyword):
    kw = str(keyword or "").lower()
    for g in GRUPOS:
        if any(k in kw for k in g["kws"]):
            return g
    return PADRAO


_UNIDADES = {"l", "ml", "cm", "mm", "m", "kg", "g", "w", "v", "un", "uni", "unid",
             "unidades", "pç", "pçs", "pcs", "peças", "peça", "x", "pol", "litro",
             "litros", "metros", "ou", "e", "com", "de", "c/"}


def nome_falado(nome, maximo=4):
    """Nome pra narração: sem medidas e números ('1,5L 2,5L' vira nada).

    Evita o TTS ler 'dois vírgula cinco éle'. A tela continua com o nome completo.
    """
    palavras = []
    for w in str(nome or "").replace("/", " ").split():
        limpo = w.strip(".,;:()[]-+").lower()
        if not limpo or any(ch.isdigit() for ch in limpo):
            continue
        bruto = w.strip(".,;:()[]+")
        if bruto.isupper() and len(bruto) <= 3 and bruto != "LED":  # COB, USB, TV...
            continue
        if limpo in _UNIDADES and not palavras:
            continue
        if limpo in _UNIDADES and limpo not in ("de", "com", "e"):
            continue
        palavras.append(w.strip(".,;:()[]+"))
        if len(palavras) >= maximo:
            break
    while palavras and palavras[-1].lower() in ("de", "com", "e", "ou"):
        palavras.pop()
    return " ".join(palavras).lower() or "achadinho"


ABERTURAS = ["Olha que achadinho:", "Achei esse aqui:", "Olha só esse:"]


def roteiro_pov(produto, nome_curto, cta):
    """Roteiro curto (~12 s): dor -> produto -> prova -> CTA. Sem 'eu testei'."""
    g = grupo(produto.get("keyword"))
    prova = ""
    try:
        if float(produto.get("nota") or 0) >= 4.7:
            prova = "Quem comprou deu nota %s." % str(produto["nota"]).replace(".", ",")
    except (TypeError, ValueError):
        pass
    try:
        d = int(round(float(produto.get("desconto") or 0)))
        if d >= 20:
            prova = "E tá com %d%% de desconto!" % d
    except (TypeError, ValueError):
        pass
    try:
        abre = ABERTURAS[int(str(produto.get("id") or 0)[-3:] or 0) % len(ABERTURAS)]
    except ValueError:
        abre = ABERTURAS[0]
    partes = [g["dor"], "%s %s." % (abre, nome_falado(nome_curto))]
    if prova:
        partes.append(prova)
    partes.append(cta)
    return " ".join(partes), g["pov"]


def _escolher(videos, semente):
    bons = []
    for v in videos:
        if (v.get("duration") or 0) < 4:
            continue
        arqs = [f for f in v.get("video_files", [])
                if (f.get("height") or 0) >= (f.get("width") or 0)
                and 960 <= (f.get("height") or 0) <= 2000
                and str(f.get("link", "")).startswith("https://")]
        if arqs:
            arqs.sort(key=lambda f: abs((f.get("height") or 0) - 1920))
            bons.append((v["id"], arqs[0]["link"]))
    if not bons:
        return None
    return bons[semente % len(bons)]


def _baixar(link, destino):
    if not os.path.exists(destino):
        with requests.get(link, stream=True, timeout=120) as d:
            d.raise_for_status()
            with open(destino, "wb") as f:
                for bloco in d.iter_content(1 << 20):
                    f.write(bloco)
    return destino


def _pixabay(q, chave, semente):
    r = requests.get("https://pixabay.com/api/videos/", params={
        "key": chave, "q": q, "video_type": "film", "safesearch": "true",
        "per_page": 20}, timeout=30)
    r.raise_for_status()
    bons = []
    for h in r.json().get("hits", []):
        if (h.get("duration") or 0) < 4:
            continue
        vs = h.get("videos") or {}
        # prefere arquivo com altura >= 1080 (o corte 9:16 precisa de resolucao)
        for tam in ("large", "medium", "small"):
            v = vs.get(tam) or {}
            if v.get("url") and (v.get("height") or 0) >= 720:
                bons.append((h["id"], v["url"]))
                break
    if not bons:
        return None
    return bons[semente % len(bons)]


def buscar_broll(produto, chave=None):
    """Baixa um video que mostra a dor (Pixabay ou Pexels). Devolve o caminho ou None."""
    chave_pixabay = os.environ.get("PIXABAY_API_KEY")
    chave = chave or os.environ.get("PEXELS_API_KEY")
    if not chave and not chave_pixabay:
        return None
    g = grupo(produto.get("keyword"))
    semente = int(hashlib.md5(("%s-%s" % (produto.get("id"), date.today())).encode())
                  .hexdigest()[:8], 16)
    buscas = g["busca"][semente % len(g["busca"]):] + g["busca"][:semente % len(g["busca"])]
    os.makedirs(CACHE, exist_ok=True)
    if chave_pixabay:
        for q in buscas:
            try:
                esc = _pixabay(q, chave_pixabay, semente)
            except (requests.RequestException, ValueError) as e:
                print("   pixabay: %s" % str(e).replace(chave_pixabay, "***"))
                continue
            if esc:
                vid, link = esc
                print("   b-roll: pixabay %s (%s)" % (vid, q))
                return _baixar(link, os.path.join(CACHE, "pixabay-%s.mp4" % vid))
    if not chave:
        return None
    for q in buscas:
        try:
            r = requests.get("https://api.pexels.com/videos/search",
                             headers={"Authorization": chave},
                             params={"query": q, "orientation": "portrait",
                                     "size": "medium", "per_page": 15}, timeout=30)
            r.raise_for_status()
            esc = _escolher(r.json().get("videos", []), semente)
        except (requests.RequestException, ValueError) as e:
            print("   pexels: %s" % e)
            continue
        if not esc:
            continue
        vid, link = esc
        print("   b-roll: pexels %s (%s)" % (vid, q))
        return _baixar(link, os.path.join(CACHE, "%s.mp4" % vid))
    return None


if __name__ == "__main__":
    import sys
    p = {"id": "1", "keyword": sys.argv[1] if len(sys.argv) > 1 else "organizador de pia",
         "nota": "4.8", "desconto": 25}
    print(json.dumps(roteiro_pov(p, "organizador de pia inox", "Comenta CASA que eu te mando o link."),
                     ensure_ascii=False))
    print(buscar_broll(p))
