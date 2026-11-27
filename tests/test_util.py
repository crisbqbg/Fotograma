import pytest

from fotograma.util import FotogramaError, corto, hhmmss, parse_tiempo


@pytest.mark.parametrize("valor,esperado", [
    (90, 90.0), (90.5, 90.5), ("90", 90.0), ("1:30", 90.0), ("01:30.5", 90.5),
    ("00:01:30.5", 90.5), ("00:01:30,5", 90.5), (" 2:00 ", 120.0), ("1:00:00", 3600.0), (0, 0.0),
])
def test_parse_tiempo_formas(valor, esperado):
    assert parse_tiempo(valor) == pytest.approx(esperado)


@pytest.mark.parametrize("valor", [-1, -0.5, "", "  ", "abc", "1:2:3:4", "1:xx", "-5"])
def test_parse_tiempo_errores(valor):
    with pytest.raises(FotogramaError):
        parse_tiempo(valor)


def test_hhmmss():
    assert hhmmss(65.25) == "00:01:05.250"
    assert hhmmss(65.25, ",") == "00:01:05,250"
    assert hhmmss(3661.5) == "01:01:01.500"
    assert hhmmss(-3) == "00:00:00.000"
    assert hhmmss(0.9996) == "00:00:01.000"


def test_corto():
    assert corto(65.9) == "00:01:05"
    assert corto(0) == "00:00:00"
    assert corto(7322) == "02:02:02"


# ---- regresiones de la revision

import subprocess  # noqa: E402

from fotograma import util  # noqa: E402
from fotograma.util import dimensiones_video, duracion_video, leer_datos  # noqa: E402

from _ayuda_video import hacer_video  # noqa: E402


@pytest.mark.parametrize("codificacion", ["utf-16", "utf-8-sig", "utf-8"])
def test_leer_datos_acepta_bom_y_utf16(tmp_path, codificacion):
    # utf-16 es lo que escribe '>' de PowerShell 5.1
    ruta = tmp_path / "d.json"
    ruta.write_bytes('{"a": "Guía"}'.encode(codificacion))
    assert leer_datos(ruta) == {"a": "Guía"}


def test_leer_datos_cp1252_da_error_claro(tmp_path):
    ruta = tmp_path / "d.yaml"
    ruta.write_bytes("titulo: Guía\n".encode("cp1252"))
    with pytest.raises(FotogramaError, match="UTF-8"):
        leer_datos(ruta)


def test_escribir_json_usa_lf(tmp_path):
    util.escribir_json(tmp_path / "x.json", {"a": 1})
    assert b"\r" not in (tmp_path / "x.json").read_bytes()


@pytest.mark.lento
def test_ffprobe_con_nombre_no_ascii(tmp_path):
    if util.buscar_programa("ffmpeg") is None:
        pytest.skip("falta ffmpeg")
    v = hacer_video(tmp_path / "GUÍA rota.mp4", 2)
    assert duracion_video(v) == pytest.approx(2, abs=0.3)
    assert dimensiones_video(v) == (320, 240)
    malo = tmp_path / "GUÍA mala.mp4"
    malo.write_bytes(b"no soy un video")
    with pytest.raises(FotogramaError):
        duracion_video(malo)
    with pytest.raises(FotogramaError):
        dimensiones_video(malo)


def test_salida_none_no_revienta(monkeypatch):
    monkeypatch.setattr(util, "requerir_programa", lambda n="ffmpeg": "ffprobe")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, None, None))
    with pytest.raises(FotogramaError):
        duracion_video("x.mp4")
    with pytest.raises(FotogramaError):
        dimensiones_video("x.mp4")
