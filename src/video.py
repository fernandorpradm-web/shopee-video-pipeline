#!/usr/bin/env python3
"""
Video vertical 1080x1920 no estilo "achadinho" (inspirado no YouTube Create):

  - fundo desfocado da propria foto
  - foto do produto com cortes a cada ~2 s (zoom em partes diferentes)
  - gancho grande no topo nos primeiros segundos
  - selo de preco / desconto
  - legenda palavra por palavra sincronizada com a narracao (ASS/libass)

Todo texto e desenhado pelo libass (legenda .ass), que quebra linha
corretamente — o drawtext antigo mostrava um simbolo no fim das linhas.
"""

import os
import shutil
import subprocess
import tempfile

LARGURA = 1080
ALTURA = 1920
FPS = 30
CARD = 980          # lado da foto do produto
Y_CARD = 430        # topo da foto
SEG = 1.8           # segundos por corte
FONTE = "DejaVu Sans"

# (zoom, centro_x, centro_y) de cada corte, em fracao da imagem
CORTES = [
    (1.00, 0.50, 0.50),
    (1.35, 0.50, 0.42),
    (1.20, 0.38, 0.55),
    (1.45, 0.60, 0.50),
    (1.10, 0.50, 0.60),
    (1.30, 0.45, 0.45),
]


def _roda(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("ffmpeg falhou:\n%s" % (p.stderr or "")[-1500:])
    return (p.stdout or "").strip()


def duracao_audio(caminho):
    out = _roda(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "csv=p=0", caminho])
    try:
        return max(2.0, float(out))
    except ValueError:
        return 5.0


# ---------------------------------------------------------------------------
# LEGENDA ASS
# ---------------------------------------------------------------------------
def _t(seg):
    seg = max(0.0, seg)
    h = int(seg // 3600)
    m = int(seg % 3600 // 60)
    s = seg % 60
    return "%d:%02d:%05.2f" % (h, m, s)


def _esc(txt):
    return (str(txt).replace("\\", "").replace("{", "(").replace("}", ")")
            .replace("\n", " ").strip())


def _palavras_estimadas(texto, dur):
    """Sem tempos do TTS: distribui as palavras proporcionalmente ao tamanho."""
    ws = str(texto).split()
    if not ws:
        return []
    total = sum(len(w) + 2 for w in ws)
    t, out = 0.15, []
    util = max(dur - 0.3, 0.5)
    for w in ws:
        d = util * (len(w) + 2) / total
        out.append((t, t + d, w))
        t += d
    return out


def _fins_de_frase(palavras, roteiro):
    """O TTS devolve palavras sem pontuacao; recupera do roteiro onde ha ponto."""
    tokens = str(roteiro or "").split()
    fins, j = set(), 0
    for i, (_, _, w) in enumerate(palavras):
        alvo = w.strip(".,!?;:").lower()
        for k in range(j, min(j + 4, len(tokens))):
            if tokens[k].strip(".,!?;:").lower() == alvo:
                if tokens[k].endswith((".", "!", "?", ",", ";", ":")):
                    fins.add(i)
                j = k + 1
                break
    return fins


def _grupos(palavras, maximo=3, roteiro=""):
    """Agrupa 2-3 palavras por tela, quebrando em pontuacao."""
    fins = _fins_de_frase(palavras, roteiro)
    grupos, atual = [], []
    for idx, p in enumerate(palavras):
        atual.append(p)
        fim_frase = idx in fins or p[2].rstrip().endswith((".", "!", "?", ","))
        if len(atual) >= maximo or fim_frase:
            grupos.append(atual)
            atual = []
    if atual:
        grupos.append(atual)
    return grupos


def _reais(v):
    try:
        return ("R$ %.2f" % float(v)).replace(".", ",")
    except (TypeError, ValueError):
        return ""


def gerar_ass(caminho, dur, palavras, gancho="", nome="", preco=None,
              desconto=None, roteiro="", pov="", inicio_produto=0.0):
    cab = """[Script Info]
ScriptType: v4.00+
PlayResX: %d
PlayResY: %d
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Gancho,%s,82,&H00FFFFFF,&H00FFFFFF,&H00101010,&H00101010,1,0,0,0,100,100,0,0,3,22,0,8,60,60,150,1
Style: Nome,%s,64,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,5,2,8,70,70,260,1
Style: Legenda,%s,92,&H00FFFFFF,&H0028C9FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,7,3,2,50,50,330,1
Style: Preco,%s,70,&H00000000,&H00000000,&H0028C9FF,&H0028C9FF,1,0,0,0,100,100,0,0,3,18,0,9,60,70,460,1
Style: Pov,%s,88,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,3,26,0,5,70,70,0,1
Style: Desconto,%s,58,&H00FFFFFF,&H00FFFFFF,&H002A2AE0,&H002A2AE0,1,0,0,0,100,100,0,0,3,14,0,7,70,60,460,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" % (LARGURA, ALTURA, FONTE, FONTE, FONTE, FONTE, FONTE, FONTE)

    ev = []
    fim_gancho = min(3.0, dur)
    if pov and inicio_produto > 0:
        fim_gancho = inicio_produto
        ev.append("Dialogue: 1,%s,%s,Pov,,0,0,0,,{\\fad(100,120)\\t(0,200,\\fscx106\\fscy106)\\t(200,400,\\fscx100\\fscy100)}%s"
                  % (_t(0), _t(fim_gancho), _esc(pov)))
    elif gancho:
        ev.append("Dialogue: 1,%s,%s,Gancho,,0,0,0,,{\\fad(120,150)}%s"
                  % (_t(0), _t(fim_gancho), _esc(gancho)))
    if nome:
        ev.append("Dialogue: 1,%s,%s,Nome,,0,0,0,,{\\fad(200,0)}%s"
                  % (_t(fim_gancho), _t(dur), _esc(nome)))
    p = _reais(preco)
    if p:
        ev.append("Dialogue: 2,%s,%s,Preco,,0,0,0,,{\\fad(150,0)\\t(0,180,\\fscx112\\fscy112)\\t(180,360,\\fscx100\\fscy100)}%s"
                  % (_t(max(0.6, inicio_produto + 0.3)), _t(dur), p))
    try:
        d = int(round(float(desconto or 0)))
    except (TypeError, ValueError):
        d = 0
    if d >= 10:
        ev.append("Dialogue: 2,%s,%s,Desconto,,0,0,0,,{\\fad(150,0)}-%d%%"
                  % (_t(max(0.9, inicio_produto + 0.5)), _t(dur), d))

    # legenda: grupo de palavras, a palavra falada em amarelo
    for g in _grupos(palavras, roteiro=roteiro):
        for i, (ini, fim, _) in enumerate(g):
            prox = g[i + 1][0] if i + 1 < len(g) else max(fim, ini + 0.25)
            partes = []
            for j, (_, _, w) in enumerate(g):
                w = _esc(w).upper()
                partes.append("{\\c&H0028C9FF&}%s{\\c&H00FFFFFF&}" % w if j == i else w)
            ev.append("Dialogue: 0,%s,%s,Legenda,,0,0,0,,%s"
                      % (_t(ini), _t(min(prox, dur)), " ".join(partes)))

    with open(caminho, "w", encoding="utf-8") as f:
        f.write(cab + "\n".join(ev) + "\n")


# ---------------------------------------------------------------------------
# VIDEO
# ---------------------------------------------------------------------------
def _filtro_cortes(dur):
    """Divide a foto em cortes de ~SEG s com zoom diferente em cada um."""
    n = max(1, int(dur // SEG) + (1 if dur % SEG > 0.05 else 0))
    partes = ["[pc]scale=%d:%d:force_original_aspect_ratio=decrease,"
              "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=white,setsar=1,split=%d%s"
              % (CARD * 2, CARD * 2, CARD * 2, CARD * 2, n,
                 "".join("[s%d]" % i for i in range(n)))]
    for i in range(n):
        z, cx, cy = CORTES[i % len(CORTES)]
        d = min(SEG, dur - i * SEG)
        frames = max(1, int(round(d * FPS)))
        # zoom avanca levemente dentro de cada corte (movimento continuo)
        partes.append(
            "[s%d]zoompan=z='%.3f+0.0012*on':d=%d:s=%dx%d:fps=%d:"
            "x='max(0,min(iw-iw/zoom,iw*%.3f-iw/zoom/2))':"
            "y='max(0,min(ih-ih/zoom,ih*%.3f-ih/zoom/2))',trim=duration=%.3f,"
            "setpts=PTS-STARTPTS[c%d]"
            % (i, z, frames, CARD, CARD, FPS, cx, cy, d, i))
    partes.append("%sconcat=n=%d:v=1:a=0[card]"
                  % ("".join("[c%d]" % i for i in range(n)), n))
    return partes


POV_SEG = 3.0       # segundos de b-roll (a dor) antes do produto


def montar_video(imagem, audio, texto, saida, palavras=None, gancho="",
                 preco=None, desconto=None, roteiro="", broll=None, pov=""):
    pasta = os.path.dirname(saida)
    if pasta:
        os.makedirs(pasta, exist_ok=True)

    dur = duracao_audio(audio) + 0.4
    if not palavras:
        palavras = _palavras_estimadas(roteiro or texto, dur - 0.4)

    tmp = tempfile.mkdtemp(prefix="vid_")
    try:
        ass = os.path.join(tmp, "legenda.ass")
        b = POV_SEG if broll else 0.0
        gerar_ass(ass, dur, palavras, gancho=gancho, nome=texto,
                  preco=preco, desconto=desconto, roteiro=roteiro or texto,
                  pov=pov, inicio_produto=b)

        if broll:
            partes = [
                "[2:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
                "fps=%d,trim=duration=%.3f,setpts=PTS-STARTPTS,eq=saturation=1.1,"
                "setsar=1,format=yuv420p[br]" % (LARGURA, ALTURA, LARGURA, ALTURA, FPS, b),
                "[0:v]split=2[pbg][pc]",
                "[pbg]scale=%d:%d:force_original_aspect_ratio=increase,"
                "crop=%d:%d,gblur=sigma=40,eq=brightness=-0.28:saturation=0.7,"
                "setsar=1[bg]" % (LARGURA, ALTURA, LARGURA, ALTURA),
            ] + _filtro_cortes(dur - b) + [
                "[bg][card]overlay=(W-w)/2:%d:shortest=1,format=yuv420p[prod]" % Y_CARD,
                "[br][prod]concat=n=2:v=1:a=0[base]",
                "[base]subtitles=%s[out]" % ass.replace(":", "\\:"),
            ]
            cmd = ["ffmpeg", "-y",
                   "-loop", "1", "-framerate", str(FPS), "-t", "%.2f" % dur, "-i", imagem,
                   "-i", audio,
                   "-stream_loop", "-1", "-ss", "0.4", "-i", broll,
                   "-filter_complex", ";".join(partes),
                   "-map", "[out]", "-map", "1:a",
                   "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                   "-pix_fmt", "yuv420p", "-r", str(FPS),
                   "-c:a", "aac", "-b:a", "128k", "-af", "apad",
                   "-t", "%.2f" % dur, "-movflags", "+faststart", saida]
            _roda(cmd)
            return saida

        partes = [
            "[0:v]split=2[pbg][pc]",
            "[pbg]scale=%d:%d:force_original_aspect_ratio=increase,"
            "crop=%d:%d,gblur=sigma=40,eq=brightness=-0.28:saturation=0.7,"
            "setsar=1[bg]" % (LARGURA, ALTURA, LARGURA, ALTURA),
        ] + _filtro_cortes(dur) + [
            "[bg][card]overlay=(W-w)/2:%d:shortest=1[base]" % Y_CARD,
            "[base]subtitles=%s[out]" % ass.replace(":", "\\:"),
        ]

        cmd = ["ffmpeg", "-y",
               "-loop", "1", "-framerate", str(FPS), "-t", "%.2f" % dur, "-i", imagem,
               "-i", audio,
               "-filter_complex", ";".join(partes),
               "-map", "[out]", "-map", "1:a",
               "-c:v", "libx264", "-preset", "medium", "-crf", "21",
               "-pix_fmt", "yuv420p", "-r", str(FPS),
               "-c:a", "aac", "-b:a", "128k", "-af", "apad",
               "-t", "%.2f" % dur, "-movflags", "+faststart", saida]
        _roda(cmd)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return saida
