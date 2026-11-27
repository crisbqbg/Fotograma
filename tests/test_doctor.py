"""Pruebas del doctor: forma de cada comprobacion y comportamiento sin ffmpeg."""
from __future__ import annotations

import pytest

from fotograma import doctor as dr
from fotograma import util


def _forma_ok(c):
    assert isinstance(c, dr.Comprobacion)
    assert c.estado in (dr.OK, dr.FALTA, dr.AVISO)
    assert isinstance(c.nombre, str) and c.nombre
    assert isinstance(c.detalle, str)
    assert isinstance(c.arreglo, str)
    if c.estado != dr.OK:
        assert c.arreglo, f"{c.nombre}: sin arreglo"


def test_doctor_devuelve_int(capsys):
    codigo = dr.doctor()
    salida = capsys.readouterr().out
    assert isinstance(codigo, int) and codigo in (0, 1)
    assert "[" in salida and ("Todo listo" in salida or "Falta:" in salida)


def test_doctor_silencioso(capsys):
    dr.doctor(verboso=False)
    assert capsys.readouterr().out == ""


def test_cada_comprobacion_tiene_su_forma():
    for c in dr.ejecutar_comprobaciones():
        _forma_ok(c)


def test_python_ok():
    c = dr.comprobar_python()
    assert c.estado == dr.OK


def test_sin_ffmpeg(monkeypatch, capsys):
    monkeypatch.setattr(util, "buscar_programa", lambda nombre="ffmpeg": None)
    c = dr.comprobar_programa("ffmpeg")
    _forma_ok(c)
    assert c.estado == dr.FALTA
    assert any(p in c.arreglo for p in ("winget", "brew", "apt"))
    assert dr.doctor() == 1
    assert "Falta:" in capsys.readouterr().out


def test_ffmpeg_solo_en_winget_avisa(monkeypatch):
    monkeypatch.setattr(util, "buscar_programa", lambda nombre="ffmpeg": "/ruta/winget/ffmpeg")
    monkeypatch.setattr(dr.shutil, "which", lambda nombre: None)
    monkeypatch.delenv("FOTOGRAMA_FFMPEG", raising=False)
    monkeypatch.setattr(dr, "_primera_linea_version", lambda ruta: "ffmpeg version x")
    c = dr.comprobar_programa("ffmpeg")
    assert c.estado == dr.AVISO and "otra terminal" in c.arreglo


def test_paquete_inexistente():
    esencial = dr.comprobar_paquete("modulo_que_no_existe_xyz", "xyz", True, "pip install xyz")
    opcional = dr.comprobar_paquete("modulo_que_no_existe_xyz", "xyz", False, "pip install xyz")
    assert esencial.estado == dr.FALTA and opcional.estado == dr.AVISO


def test_modelo_en_cache(monkeypatch, tmp_path):
    (tmp_path / "models--Systran--faster-whisper-large-v3-turbo").mkdir()
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path))
    assert dr.comprobar_modelo().estado == dr.OK


def test_modelo_sin_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path))
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    monkeypatch.setattr(dr.Path, "home", classmethod(lambda cls: tmp_path / "casa"))
    c = dr.comprobar_modelo()
    assert c.estado == dr.AVISO and "1,6 GB" in c.detalle


def test_disco_poco_espacio(monkeypatch):
    class Uso:
        free = 1 * 1024 ** 3

    monkeypatch.setattr(dr.shutil, "disk_usage", lambda ruta: Uso)
    assert dr.comprobar_disco().estado == dr.AVISO


def test_version_con_salida_none_no_revienta(monkeypatch):
    class R:
        stdout = None
        stderr = None

    monkeypatch.setattr(dr.subprocess, "run", lambda *a, **k: R())
    assert dr._primera_linea_version("ffmpeg") == ""
