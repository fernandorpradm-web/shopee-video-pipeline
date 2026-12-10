#!/usr/bin/env python3
"""Narração com a voz de IA do Google Gemini (bem mais natural que o edge-tts).

Precisa do secret GEMINI_API_KEY (Google AI Studio). A cota grátis é pequena
(~10 pedidos/dia, 3 por minuto), suficiente para 3 vídeos por dia.
Se falhar, o pipeline volta para o edge-tts.
"""
import base64
import os
import subprocess
import time

import requests

API = "https://generativelanguage.googleapis.com/v1beta"
ESTILO = ("Leia em português do Brasil, com tom natural e animado, como uma amiga "
          "contando uma descoberta legal pra outra, sem soar como locutora: ")
_modelo_cache = None


def modelo_tts(chave):
    """Escolhe o modelo de TTS disponível (os nomes mudam entre versões)."""
    global _modelo_cache
    if os.environ.get("GEMINI_TTS_MODELO"):
        return os.environ["GEMINI_TTS_MODELO"]
    if _modelo_cache:
        return _modelo_cache
    r = requests.get(API + "/models", params={"pageSize": 200},
                     headers={"x-goog-api-key": chave}, timeout=30)
    r.raise_for_status()
    nomes = [m["name"].split("/")[-1] for m in r.json().get("models", [])
             if "tts" in m["name"].lower()]
    if not nomes:
        raise RuntimeError("nenhum modelo de TTS disponível nessa chave")
    nomes.sort(key=lambda n: ("flash" not in n, n), reverse=False)
    # prefere o flash mais novo
    flash = sorted([n for n in nomes if "flash" in n], reverse=True)
    _modelo_cache = (flash or nomes)[0]
    return _modelo_cache


def gerar_audio_gemini(texto, saida, voz=None, chave=None, tentativas=3):
    chave = chave or os.environ["GEMINI_API_KEY"]
    voz = voz or os.environ.get("GEMINI_VOZ") or "Kore"
    modelo = modelo_tts(chave)
    corpo = {
        "contents": [{"parts": [{"text": ESTILO + texto}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voz}}},
        },
    }
    for i in range(tentativas):
        r = requests.post("%s/models/%s:generateContent" % (API, modelo),
                          headers={"x-goog-api-key": chave}, json=corpo, timeout=120)
        if r.status_code == 429 and i + 1 < tentativas:
            time.sleep(25)
            continue
        if r.status_code >= 400:
            raise RuntimeError("Gemini TTS %s: %s" % (r.status_code, r.text[:300]))
        break
    partes = r.json()["candidates"][0]["content"]["parts"]
    pcm = base64.b64decode(next(p["inlineData"]["data"] for p in partes if "inlineData" in p))
    bruto = saida + ".pcm"
    with open(bruto, "wb") as f:
        f.write(pcm)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", "24000",
                    "-ac", "1", "-i", bruto, "-af",
                    "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                    "silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                    "-b:a", "128k", saida], check=True)
    os.remove(bruto)
    return modelo
