import sys
import types

import pytest

from fotograma.transcribir import escribir_salidas, formato_srt, formato_txt, transcribir
from fotograma.util import FotogramaError, buscar_programa

from _ayuda_video import hacer_video

SEGS = [{"inicio": 0.0, "fin": 2.1, "texto": "Hola", "palabras": []},
        {"inicio": 3661.5, "fin": 3663.0, "texto": "Adios", "palabras": []}]


def test_formatos():
    assert formato_txt(SEGS) == "[00:00:00] Hola\n[01:01:01] Adios\n"
    srt = formato_srt(SEGS)
    assert srt.startswith("1\n00:00:00,000 --> 00:00:02,100\nHola\n\n2\n01:01:01,500 --> 01:01:03,000\nAdios")


def test_escribir_salidas(tmp_path):
    escribir_salidas(tmp_path, {"video": "a.mp4", "segmentos": SEGS})
    for n in ("transcripcion.json", "transcripcion.srt", "transcripcion.txt"):
        assert (tmp_path / n).is_file()


def test_escribir_salidas_usa_lf(tmp_path):
    escribir_salidas(tmp_path, {"video": "a.mp4", "segmentos": SEGS})
    for n in ("transcripcion.srt", "transcripcion.txt"):
        assert b"\r" not in (tmp_path / n).read_bytes()


@pytest.mark.lento
def test_error_al_cargar_el_modelo_da_mensaje_claro(tmp_path, monkeypatch):
    if buscar_programa("ffmpeg") is None:
        pytest.skip("falta ffmpeg")
    video = hacer_video(tmp_path / "GUÍA rota.mp4", 2)

    class SinRed:
        def __init__(self, *a, **k):
            raise OSError("no se pudo conectar con huggingface.co")

    falso = types.ModuleType("faster_whisper")
    falso.WhisperModel = SinRed
    falso.BatchedInferencePipeline = object
    monkeypatch.setitem(sys.modules, "faster_whisper", falso)
    with pytest.raises(FotogramaError, match="Hugging Face.*red"):
        transcribir(video, tmp_path / "s")
