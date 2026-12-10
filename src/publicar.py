#!/usr/bin/env python3
"""
Publica direto nas redes, sem Metricool, pelas APIs oficiais e gratuitas.

  instagram -> Reels  (Instagram Graph API, conta Profissional ligada à Página)
  facebook  -> Reels da Página (Facebook Graph API)
  youtube   -> Shorts (YouTube Data API v3)

A cada execução publica 1 vídeo por rede: o mais antigo de videos.json que
ainda não foi publicado naquela rede (controle em publicados.json).
Rede sem credencial é pulada sem erro.

Secrets usados:
  META_TOKEN       token da Página (longa duração) ou token de usuário longo
  META_PAGE_ID     (opcional) id da Página do Facebook
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN

Uso:
  python src/publicar.py                 # todas as redes configuradas
  python src/publicar.py --redes youtube # só uma
  python src/publicar.py --seco          # só mostra o que faria
"""

import argparse
import json
import os
import sys
import time

import requests

API = "https://graph.facebook.com/" + os.environ.get("META_API_VERSION", "v23.0")
VER = os.environ.get("META_API_VERSION", "v23.0")
CANAL = os.environ.get("CANAL_TELEGRAM", "t.me/achadinhosmamamiseller")
HASHTAGS = "#achadinhos #casaecozinha #utilidadesdomesticas #organizacao #achadinhosshopee"


# ---------------------------------------------------------------- textos

def _frases(roteiro):
    partes, buf = [], ""
    for ch in roteiro or "":
        buf += ch
        if ch in ".!?":
            partes.append(buf.strip())
            buf = ""
    if buf.strip():
        partes.append(buf.strip())
    return partes


def _corpo(v):
    """Roteiro sem a frase de CTA (a CTA vai no fim da legenda)."""
    cta = ("comenta", "link", "canal", "direct")
    fr = [f for f in _frases(v.get("roteiro")) if not any(c in f.lower() for c in cta)]
    return " ".join(fr) or (v.get("texto_tela") or v.get("titulo") or "")


def _selo(v):
    bits = []
    try:
        if int(v.get("desconto") or 0) >= 10:
            bits.append("%d%% OFF" % int(v["desconto"]))
    except (TypeError, ValueError):
        pass
    if v.get("nota"):
        bits.append("⭐ %s" % v["nota"])
    return " · ".join(bits)


def legenda_social(v):
    linhas = [_corpo(v), "", v.get("titulo") or ""]
    if _selo(v):
        linhas.append(_selo(v))
    linhas += ["",
               "👉 Comenta CASA que eu te mando o link",
               "🔔 Todos os achadinhos no canal do Telegram (link na bio)",
               "", "Preço pode mudar. Link de afiliado.", "", HASHTAGS]
    return "\n".join(linhas)[:2100]


def legenda_facebook(v):
    linhas = [_corpo(v), "", v.get("titulo") or ""]
    if _selo(v):
        linhas.append(_selo(v))
    linhas += ["", "🛒 Link: %s" % (v.get("link_video") or ""),
               "🔔 Canal de achadinhos: %s" % CANAL,
               "", "Preço pode mudar. Link de afiliado.", "", HASHTAGS]
    return "\n".join(linhas)


def titulo_youtube(v):
    base = (v.get("texto_tela") or v.get("titulo") or "Achadinho de casa").strip()
    t = "%s #shorts" % base
    return t[:100]


def descricao_youtube(v):
    linhas = [_corpo(v), "", v.get("titulo") or ""]
    if _selo(v):
        linhas.append(_selo(v))
    linhas += ["", "🛒 Link do produto: %s" % (v.get("link_video") or ""),
               "🔔 Canal com todos os achadinhos: https://%s" % CANAL,
               "", "Preço pode mudar. Link de afiliado: posso receber comissão sem custo extra pra você.",
               "", "#shorts " + HASHTAGS]
    return "\n".join(linhas)[:4900]


# ---------------------------------------------------------------- util

def baixar(url, destino):
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(destino, "wb") as f:
            for bloco in r.iter_content(1 << 20):
                f.write(bloco)
    return destino


def _ok(r):
    if r.status_code >= 400:
        raise RuntimeError("%s %s: %s" % (r.request.method, r.url.split("?")[0], r.text[:500]))
    return r.json() if r.content else {}


# ---------------------------------------------------------------- Meta

class Meta:
    def __init__(self, token, page_id=None):
        self.page_id, self.page_token = None, None
        r = requests.get(API + "/me/accounts", params={
            "access_token": token, "fields": "id,name,access_token"}, timeout=30)
        dados = r.json() if r.ok else {}
        paginas = dados.get("data") or []
        if paginas:  # token de usuário
            pag = next((p for p in paginas if p["id"] == page_id), paginas[0])
            self.page_id, self.page_token = pag["id"], pag["access_token"]
        else:
            me = _ok(requests.get(API + "/me", params={
                "access_token": token, "fields": "id,name", "metadata": "1"}, timeout=30))
            rp = requests.get(API + "/me/permissions", params={"access_token": token}, timeout=30)
            perms = (rp.json().get("data") or []) if rp.ok else []
            concedidas = [x["permission"] for x in perms if x.get("status") == "granted"]
            if (me.get("metadata") or {}).get("type") != "page":  # é token de usuário, mas sem Páginas na lista
                print("Meta: token de USUÁRIO de %s; permissões: %s" % (me.get("name"), ", ".join(concedidas)))
                if not r.ok:
                    print("Meta: /me/accounts respondeu %s" % r.text[:300])
                if not page_id:
                    raise RuntimeError(
                        "o token não lista nenhuma Página. Gere de novo marcando a Página no login "
                        "(e as permissões pages_show_list e business_management), ou salve o secret META_PAGE_ID")
                pg = _ok(requests.get(API + "/" + page_id, params={
                    "access_token": token, "fields": "id,name,access_token"}, timeout=30))
                if not pg.get("access_token"):
                    raise RuntimeError("sem acesso de administrador à Página %s com esse token" % page_id)
                self.page_id, self.page_token = pg["id"], pg["access_token"]
            else:  # já é token de Página
                self.page_id, self.page_token = page_id or me["id"], token
        info = _ok(requests.get(API + "/" + self.page_id, params={
            "access_token": self.page_token,
            "fields": "name,instagram_business_account"}, timeout=30))
        self.page_nome = info.get("name")
        self.ig_id = (info.get("instagram_business_account") or {}).get("id")

    def instagram(self, v, arquivo):
        if not self.ig_id:
            raise RuntimeError("Página sem conta do Instagram Profissional vinculada")
        c = _ok(requests.post(API + "/%s/media" % self.ig_id, data={
            "media_type": "REELS", "upload_type": "resumable",
            "caption": legenda_social(v), "share_to_feed": "true",
            "access_token": self.page_token}, timeout=60))
        cid = c["id"]
        tam = os.path.getsize(arquivo)
        with open(arquivo, "rb") as f:
            _ok(requests.post("https://rupload.facebook.com/ig-api-upload/%s/%s" % (VER, cid),
                              headers={"Authorization": "OAuth " + self.page_token,
                                       "offset": "0", "file_size": str(tam)},
                              data=f, timeout=600))
        for _ in range(60):
            st = _ok(requests.get(API + "/" + cid, params={
                "fields": "status_code,status", "access_token": self.page_token}, timeout=30))
            if st.get("status_code") == "FINISHED":
                break
            if st.get("status_code") in ("ERROR", "EXPIRED"):
                raise RuntimeError("Instagram recusou o vídeo: %s" % st)
            time.sleep(10)
        else:
            raise RuntimeError("Instagram não terminou de processar em 10 min")
        pub = _ok(requests.post(API + "/%s/media_publish" % self.ig_id, data={
            "creation_id": cid, "access_token": self.page_token}, timeout=60))
        return pub.get("id")

    def facebook(self, v, arquivo):
        ini = _ok(requests.post(API + "/%s/video_reels" % self.page_id, data={
            "upload_phase": "start", "access_token": self.page_token}, timeout=60))
        vid = ini["video_id"]
        tam = os.path.getsize(arquivo)
        with open(arquivo, "rb") as f:
            _ok(requests.post(ini.get("upload_url") or
                              "https://rupload.facebook.com/video-upload/%s/%s" % (VER, vid),
                              headers={"Authorization": "OAuth " + self.page_token,
                                       "offset": "0", "file_size": str(tam)},
                              data=f, timeout=600))
        _ok(requests.post(API + "/%s/video_reels" % self.page_id, data={
            "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
            "description": legenda_facebook(v), "access_token": self.page_token}, timeout=60))
        return vid


# ---------------------------------------------------------------- YouTube

class YouTube:
    def __init__(self, cid, segredo, refresh):
        t = _ok(requests.post("https://oauth2.googleapis.com/token", data={
            "client_id": cid, "client_secret": segredo,
            "refresh_token": refresh, "grant_type": "refresh_token"}, timeout=30))
        self.token = t["access_token"]

    def publicar(self, v, arquivo):
        meta = {
            "snippet": {"title": titulo_youtube(v), "description": descricao_youtube(v),
                        "tags": ["achadinhos", "casa", "cozinha", "shopee", v.get("keyword") or ""],
                        "categoryId": "26", "defaultLanguage": "pt-BR"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        }
        r = requests.post(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            headers={"Authorization": "Bearer " + self.token,
                     "Content-Type": "application/json; charset=UTF-8",
                     "X-Upload-Content-Type": "video/mp4",
                     "X-Upload-Content-Length": str(os.path.getsize(arquivo))},
            data=json.dumps(meta), timeout=60)
        _ok(r)
        with open(arquivo, "rb") as f:
            res = _ok(requests.put(r.headers["Location"], data=f,
                                   headers={"Content-Type": "video/mp4"}, timeout=900))
        priv = (res.get("status") or {}).get("privacyStatus")
        if priv != "public":
            print("  ⚠️ YouTube deixou o vídeo como %s (projeto Google não verificado?)" % priv)
        return res.get("id")


# ---------------------------------------------------------------- principal

def carregar(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def pendentes(publicados, rede):
    """Vídeos ainda não publicados na rede, do mais antigo pro mais novo."""
    feitos = set(publicados.get(rede, {}).keys())
    fila = []
    for v in carregar("videos.json", {}).get("videos", []):
        if v.get("id") and v["id"] not in feitos:
            fila.append(v)
    return fila


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--redes", default="instagram,facebook,youtube")
    ap.add_argument("--seco", action="store_true")
    a = ap.parse_args()
    redes = [r.strip() for r in a.redes.split(",") if r.strip()]

    publicados = carregar("publicados.json", {})
    meta = yt = None
    erros = 0

    if ("instagram" in redes or "facebook" in redes) and os.environ.get("META_TOKEN"):
        try:
            meta = Meta(os.environ["META_TOKEN"], os.environ.get("META_PAGE_ID") or None)
            print("Meta: Página %s (%s), Instagram %s" % (meta.page_nome, meta.page_id, meta.ig_id))
        except Exception as e:
            print("Meta: credencial inválida — %s" % e)
            erros += 1
    if "youtube" in redes and os.environ.get("YT_REFRESH_TOKEN"):
        try:
            yt = YouTube(os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"],
                         os.environ["YT_REFRESH_TOKEN"])
        except Exception as e:
            print("YouTube: credencial inválida — %s" % e)
            erros += 1

    funcs = {
        "instagram": meta.instagram if meta else None,
        "facebook": meta.facebook if meta else None,
        "youtube": yt.publicar if yt else None,
    }
    os.makedirs("saida", exist_ok=True)
    for rede in redes:
        if not funcs.get(rede):
            print("%s: sem credencial — pulando" % rede)
            continue
        fila = pendentes(publicados, rede)
        if not fila:
            print("%s: nada novo pra publicar" % rede)
            continue
        v = fila[0]
        print("%s: %s — %s" % (rede, v["id"], v.get("texto_tela")))
        if a.seco:
            continue
        try:
            arq = os.path.join("saida", v["id"] + ".mp4")
            if not os.path.exists(arq):
                baixar(v["video_url"], arq)
            pid = funcs[rede](v, arq)
            publicados.setdefault(rede, {})[v["id"]] = {
                "post": pid, "em": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            print("  ✅ publicado: %s" % pid)
        except Exception as e:
            erros += 1
            print("  ❌ %s" % e)

    if not a.seco:
        with open("publicados.json", "w", encoding="utf-8") as f:
            json.dump(publicados, f, ensure_ascii=False, indent=2)
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
