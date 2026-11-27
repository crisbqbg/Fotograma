"""Regresiones de la revision final de guia.py: salida atomica, imagenes propias, cache por video y
tiempos fuera del video."""
from __future__ import annotations

import os
import subprocess

import pytest
import yaml
from PIL import Image

from fotograma import guia as g
from fotograma.util import FotogramaError, buscar_programa


def _png(ruta, color="white", tam=(400, 300)):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", tam, color).save(ruta)
    return ruta


def _guia(carpeta, pasos, **extra):
    datos = {"titulo": "Prueba", "pasos": pasos, **extra}
    ruta = carpeta / "guia.yaml"
    ruta.write_text(yaml.safe_dump(datos, allow_unicode=True), encoding="utf-8")
    return ruta


def _video(destino, tam="320x240", segundos=3):
    ffmpeg = buscar_programa("ffmpeg")
    subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"testsrc2=size={tam}:rate=10:duration={segundos}", "-pix_fmt", "yuv420p", str(destino)],
                   check=True)
    return destino


requiere_ffmpeg = pytest.mark.skipif(buscar_programa("ffmpeg") is None, reason="falta ffmpeg")


def test_no_borra_imagenes_propias_dentro_de_capturas(tmp_path):
    propia = _png(tmp_path / "capturas" / "mia.png")
    ruta = _guia(tmp_path, [{"titulo": "Uno", "imagen": "capturas/mia.png"}])
    with pytest.raises(FotogramaError, match="se borraria"):
        g.construir_guia(ruta, tmp_path, ["md"])
    assert propia.is_file()


def test_fallo_a_medias_deja_la_guia_anterior_entera(tmp_path):
    _png(tmp_path / "a.png")
    ruta = _guia(tmp_path, [{"titulo": "Uno", "imagen": "a.png"}])
    g.construir_guia(ruta, None, ["md"])
    previa = tmp_path / "salida" / "capturas" / "paso-01-1.png"
    assert previa.is_file()
    # Una imagen que no es imagen falla al abrirla, despues de validar.
    (tmp_path / "rota.png").write_text("no soy una imagen", encoding="utf-8")
    ruta = _guia(tmp_path, [{"titulo": "Uno", "imagen": "a.png"}, {"titulo": "Dos", "imagen": "rota.png"}])
    with pytest.raises(FotogramaError, match="Paso 2, captura 1"):
        g.construir_guia(ruta, None, ["md"])
    assert previa.is_file()
    assert not (tmp_path / "salida" / ".capturas_nuevas").exists()


@pytest.mark.lento
@requiere_ffmpeg
def test_validar_detecta_tiempo_fuera_del_video(tmp_path):
    _video(tmp_path / "v.mp4")
    ruta = _guia(tmp_path, [{"titulo": "Uno", "tiempo": 5}], video="v.mp4")
    errores = g.validar_guia(g.cargar_guia(ruta))
    assert any("pasa de la duracion" in e for e in errores)


@pytest.mark.lento
@requiere_ffmpeg
def test_cache_de_cuadros_distingue_videos(tmp_path):
    _video(tmp_path / "horizontal.mp4", "320x240")
    _video(tmp_path / "vertical.mp4", "240x320")
    os.utime(tmp_path / "vertical.mp4", (1_000_000, 1_000_000))  # el nuevo video es "mas antiguo"
    ruta = _guia(tmp_path, [{"titulo": "Uno", "tiempo": 1}], video="horizontal.mp4")
    g.construir_guia(ruta, None, ["md"])
    ruta = _guia(tmp_path, [{"titulo": "Uno", "tiempo": 1}], video="vertical.mp4")
    g.construir_guia(ruta, None, ["md"])
    with Image.open(tmp_path / "salida" / "capturas" / "paso-01-1.png") as im:
        assert im.size == (240, 320)
