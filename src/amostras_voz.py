#!/usr/bin/env python3
"""Gera a mesma fala em todas as vozes pt-BR do edge-tts e manda pro Telegram.

Uso (workflow "Amostras de voz"): python src/amostras_voz.py
Escolha a melhor e salve o nome dela na variável TTS_VOZ do repositório.
"""
import asyncio
import os

import edge_tts
import requests

TEXTO = ("Seu pão endurece rápido? Achei esse aqui: pote hermético porta pão. "
         "E tá com 31% de desconto! O link tá no canal de achadinhos.")


async def main():
    vozes = [v["ShortName"] for v in await edge_tts.list_voices()
             if v["Locale"] == "pt-BR"]
    token, chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    os.makedirs("saida", exist_ok=True)
    for voz in vozes:
        for rate in ("+0%", "+12%"):
            arq = "saida/%s_%s.mp3" % (voz, rate.strip("+%"))
            try:
                await edge_tts.Communicate(TEXTO, voz, rate=rate).save(arq)
            except Exception as e:
                print("%s: %s" % (voz, e))
                continue
            nome = "%s (velocidade %s)" % (voz, rate)
            with open(arq, "rb") as f:
                requests.post("https://api.telegram.org/bot%s/sendAudio" % token,
                              data={"chat_id": chat, "title": nome, "caption": nome},
                              files={"audio": (os.path.basename(arq), f, "audio/mpeg")},
                              timeout=60)
            print("enviado:", nome)


if __name__ == "__main__":
    asyncio.run(main())
