"""Pruebas del video sintetico. La parte de ffmpeg es lenta y se salta si falta ffmpeg."""
from __future__ import annotations

import json
import subprocess

import pytest

from fotograma import sintetico, util


def test_dibujar_pantalla_boton_tiene_color_de_boton():
    imagen, elementos = sintetico.dibujar_pantalla("lista")
    assert imagen.size == (1280, 720)
    x, y, w, h = elementos["boton_nueva_tarea"]
    # En el centro va el texto del boton: el color dominante de la caja es el del boton.
    caja = imagen.crop((x, y, x + w, y + h))
    dominante = max(caja.getcolors(maxcolors=w * h))[1]
    assert dominante == sintetico.COLOR_BOTON
    # Un punto del interior, lejos del texto, tambien.
    assert imagen.getpixel((x + 8, y + h // 2)) == sintetico.COLOR_BOTON


@pytest.mark.parametrize("nombre", sintetico.PANTALLAS)
def test_cajas_dentro_de_la_imagen(nombre):
    imagen, elementos = sintetico.dibujar_pantalla(nombre)
    assert elementos
    for clave, (x, y, w, h) in elementos.items():
        assert x >= 0 and y >= 0 and w > 0 and h > 0, clave
        assert x + w <= imagen.width and y + h <= imagen.height, clave


def test_dibujar_es_determinista():
    a, ea = sintetico.dibujar_pantalla("formulario_lleno")
    b, eb = sintetico.dibujar_pantalla("formulario_lleno")
    assert a.tobytes() == b.tobytes() and ea == eb


def test_pantalla_desconocida():
    with pytest.raises(util.FotogramaError):
        sintetico.dibujar_pantalla("no_existe")


def _ffprobe_json(video, *args):
    ffprobe = util.requerir_programa("ffprobe")
    r = subprocess.run([ffprobe, "-v", "error", "-of", "json", *args, str(video)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


@pytest.mark.lento
def test_generar_video(tmp_path):
    if not (util.buscar_programa("ffmpeg") and util.buscar_programa("ffprobe")):
        pytest.skip("falta ffmpeg/ffprobe")
    datos = sintetico.generar_video(tmp_path)
    video = tmp_path / "demo.mp4"
    assert video.is_file() and video.stat().st_size < 1_000_000

    info = _ffprobe_json(video, "-show_streams", "-show_format")
    tipos = {s["codec_type"]: s for s in info["streams"]}
    assert tipos["video"]["width"] == 1280 and tipos["video"]["height"] == 720
    assert tipos["video"]["codec_name"] == "h264"
    assert "audio" in tipos and tipos["audio"]["codec_name"] == "aac"
    assert float(info["format"]["duration"]) == pytest.approx(20.0, abs=1.0)

    en_disco = json.loads((tmp_path / "pantallas.json").read_text(encoding="utf-8"))
    assert en_disco == datos
    assert datos["narrado"] is False and datos["video"] == "demo.mp4"
    assert (datos["ancho"], datos["alto"]) == (1280, 720)
    assert len(datos["pantallas"]) >= 4
    anterior = 0.0
    for p in datos["pantallas"]:
        assert p["desde"] == pytest.approx(anterior) and p["hasta"] > p["desde"]
        anterior = p["hasta"]
        for clave, (x, y, w, h) in p["elementos"].items():
            assert 0 <= x and 0 <= y and x + w <= 1280 and y + h <= 720, clave
    assert "boton_nueva_tarea" in datos["pantallas"][0]["elementos"]
