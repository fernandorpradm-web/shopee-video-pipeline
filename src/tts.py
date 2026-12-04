import edge_tts


async def gerar_audio(texto: str, saida: str, voz: str = "pt-BR-FranciscaNeural"):
    """Gera a narração em MP3 (edge-tts) e devolve o tempo de cada palavra.

    Retorna lista de (inicio_s, fim_s, palavra). Vazia se a versão do
    edge-tts não informar as palavras — o vídeo então distribui o texto
    pela duração do áudio.
    """
    try:
        com = edge_tts.Communicate(texto, voz, rate="+8%", boundary="WordBoundary")
    except TypeError:  # edge-tts antigo, sem o parametro boundary
        com = edge_tts.Communicate(texto, voz, rate="+8%")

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
