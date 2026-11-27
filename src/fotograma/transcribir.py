"""Transcripcion local con faster-whisper y marca de tiempo por palabra.

Por que cada parametro (medido en la herramienta de la que sale esta):
- El audio lo decodifica ffmpeg a 16 kHz mono f32le y se pasa el array de numpy: faster-whisper
  1.2.1 abre los archivos con PyAV y PyAV 19 ya no acepta un parametro que le pasa.
- BatchedInferencePipeline con lote 4: con 8 revienta la pila de CTranslate2 en Windows
  (0xC00000FD); 4 termina bien y es el mas rapido de los que terminan.
- word_timestamps: el indice reparte lo dicho entre capturas por PALABRA, no por segmento (los
  segmentos de whisper duran unos 30 s y casarian mal con capturas cada pocos segundos).
- vad_filter con min_silence_duration_ms 500 y beam_size 5: calibrados sobre grabaciones de
  pantalla con voz; el VAD evita que whisper invente texto en los silencios.
- hilos por defecto max(1, cpu_count - 2): deja dos nucleos libres para el resto del equipo.
- idioma None: deteccion automatica; vocabulario va como initial_prompt (contexto para nombres).

Nada sale de la maquina: el modelo se descarga una vez y el audio no se sube.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from .util import FotogramaError, corto, duracion_video, escribir_json, hhmmss, requerir_programa


def tiene_audio(video: str | os.PathLike) -> bool:
    """True si ffprobe ve al menos una pista de audio."""
    ffprobe = requerir_programa("ffprobe")
    r = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
         "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if r.returncode != 0:
        raise FotogramaError(f"ffprobe no pudo leer {video}: {(r.stderr or '').strip()[:300]}")
    return bool((r.stdout or "").strip())


def leer_audio(video: str | os.PathLike):
    """Decodifica a 16 kHz mono float32 con ffmpeg y devuelve un array de numpy."""
    import numpy as np

    ffmpeg = requerir_programa("ffmpeg")
    r = subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
         "-f", "f32le", "-"],
        capture_output=True,
    )
    if r.returncode != 0:
        raise FotogramaError(f"ffmpeg no pudo decodificar el audio: {r.stderr.decode('utf-8', 'replace')[-300:]}")
    return np.frombuffer(r.stdout, dtype=np.float32)


def formato_srt(segmentos: list[dict]) -> str:
    """Texto del .srt a partir de los segmentos de 4.1 (funcion pura)."""
    bloques = []
    for i, s in enumerate(segmentos, 1):
        bloques.append(f"{i}\n{hhmmss(s['inicio'], ',')} --> {hhmmss(s['fin'], ',')}\n{s['texto']}\n")
    return "\n".join(bloques)


def formato_txt(segmentos: list[dict]) -> str:
    """Texto del .txt: una linea por segmento, [hh:mm:ss] texto (funcion pura)."""
    return "".join(f"[{corto(s['inicio'])}] {s['texto']}\n" for s in segmentos)


def escribir_salidas(salida: str | os.PathLike, datos: dict) -> None:
    """Escribe transcripcion.json, .srt y .txt a partir del dict de 4.1."""
    salida = Path(salida)
    escribir_json(salida / "transcripcion.json", datos)
    (salida / "transcripcion.srt").write_text(formato_srt(datos["segmentos"]), encoding="utf-8", newline="\n")
    (salida / "transcripcion.txt").write_text(formato_txt(datos["segmentos"]), encoding="utf-8", newline="\n")


def _segmento_a_dict(seg) -> dict:
    return {
        "inicio": round(seg.start, 2),
        "fin": round(seg.end, 2),
        "texto": seg.text.strip(),
        "palabras": [
            {"inicio": round(w.start, 2), "fin": round(w.end, 2), "palabra": w.word.strip(),
             "prob": round(w.probability, 3)}
            for w in (seg.words or [])
        ],
    }


def transcribir(video, salida, modelo: str = "large-v3-turbo", idioma: str | None = None,
                vocabulario: str | None = None, hilos: int | None = None, lote: int = 4,
                dispositivo: str = "cpu", tipo_calculo: str = "int8") -> dict:
    """Transcribe el video y escribe transcripcion.json/.srt/.txt en `salida`. Devuelve el dict de 4.1."""
    video = Path(video)
    if not video.is_file():
        raise FotogramaError(f"No existe el video {video}")
    requerir_programa("ffmpeg")
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    inicio = time.time()
    hilos = hilos or max(1, (os.cpu_count() or 4) - 2)

    base = {"video": video.name, "modelo": modelo, "idioma": idioma, "duracion": 0.0,
            "segundos_proceso": 0.0, "segmentos": []}

    # Sin pista de audio o con audio vacio no se carga el modelo: 0 segmentos.
    audio = leer_audio(video) if tiene_audio(video) else None
    if audio is None or audio.size == 0:
        base["duracion"] = round(duracion_video(video), 2)
        base["segundos_proceso"] = round(time.time() - inicio, 1)
        escribir_salidas(salida, base)
        print("Sin audio que transcribir: 0 segmentos.", flush=True)
        return base

    try:
        from faster_whisper import BatchedInferencePipeline, WhisperModel
    except ImportError:
        raise FotogramaError(
            'Falta faster-whisper. Instalalo con: pip install -e ".[video]"'
        ) from None

    try:
        mod = WhisperModel(modelo, device=dispositivo, compute_type=tipo_calculo, cpu_threads=hilos)
    except Exception as e:  # sin red, proxy, cache incompleta, modelo inexistente...
        raise FotogramaError(
            f"No se pudo cargar el modelo de transcripcion {modelo!r} ({type(e).__name__}: "
            f"{str(e)[:200]}). La primera vez el modelo se descarga de Hugging Face: hace falta red "
            "(o proxy configurado), o copiar la cache de modelos de otra maquina."
        ) from None
    pipeline = BatchedInferencePipeline(model=mod)
    segmentos, info = pipeline.transcribe(
        audio,
        language=idioma,
        batch_size=lote,
        beam_size=5,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        initial_prompt=vocabulario,
    )
    lista = []
    for seg in segmentos:
        d = _segmento_a_dict(seg)
        lista.append(d)
        print(f"[{corto(seg.start)}] {d['texto']}", flush=True)

    base.update({
        "idioma": info.language,
        "duracion": round(info.duration, 2),
        "segundos_proceso": round(time.time() - inicio, 1),
        "segmentos": lista,
    })
    escribir_salidas(salida, base)
    print(f"{len(lista)} segmentos en {base['segundos_proceso']:.0f} s", flush=True)
    return base
