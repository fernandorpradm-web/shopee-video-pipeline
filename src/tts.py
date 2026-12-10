import os
import edge_tts


async def gerar_audio(texto: str, saida: str, voz: str = "pt-BR-FranciscaNeural",
                      rate: str = os.environ.get("TTS_RATE") or "+8%",
                      pitch: str = os.environ.get("TTS_PITCH") or "+0Hz"):
    """Gera a narração em MP3 (edge-tts) e devolve o tempo de cada palavra.

    Retorna lista de (inicio_s, fim_s, palavra). Vazia se a versão do
    edge-tts não informar as palavras — o vídeo então distribui o texto
    pela duração do áudio.
    """
    if os.environ.get("GEMINI_API_KEY"):
        try:
            from tts_gemini import gerar_audio_gemini
            modelo = gerar_audio_gemini(texto, saida)
            print("   voz: Gemini (%s)" % modelo)
            return []  # sem tempos por palavra: o vídeo distribui a legenda
        except Exception as e:
            print("   Gemini TTS falhou, usando edge-tts: %s" % str(e)[:200])
    try:
        com = edge_tts.Communicate(texto, voz, rate=rate, pitch=pitch, boundary="WordBoundary")
    except TypeError:  # edge-tts antigo, sem o parametro boundary
        com = edge_tts.Communicate(texto, voz, rate=rate, pitch=pitch)

    palavras = []
    with open(saida, "wb") as f:
        async for parte in com.stream():
            if parte["type"] == "audio":
                f.write(parte["data"])
            elif parte["type"] == "WordBoundary":
                ini = parte["offset"] / 1e7
                fim = (parte["offset"] + parte["duration"]) / 1e7
                palavras.append((ini, fim, parte["text"]))
    return palavras
