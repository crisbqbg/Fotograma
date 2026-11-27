"""Pruebas de punta a punta (lentas): necesitan ffmpeg; la de crv, ademas claude-real-video."""
from __future__ import annotations

import importlib.util
import re
import zipfile

import pytest

from fotograma import cli
from fotograma.util import buscar_programa, leer_datos

pytestmark = pytest.mark.lento

CAPTURAS = ["paso-01-1.png", "paso-02-1.png", "paso-03-1.png", "paso-03-2.png",
            "paso-04-1.png", "paso-05-1.png"]


@pytest.fixture(autouse=True)
def _requiere_ffmpeg():
    if buscar_programa("ffmpeg") is None:
        pytest.skip("falta ffmpeg")


def test_ejemplo_sin_preparar(tmp_path, capsys):
    ej = tmp_path / "ej"
    assert cli.main(["ejemplo", str(ej), "--sin-preparar"]) == 0
    capsys.readouterr()
    assert (ej / "demo.mp4").is_file()
    assert (ej / "guia.yaml").is_file()
    sal = ej / "salida"
    for nombre in ("guia.md", "guia.html", "guia.docx"):
        assert (sal / nombre).stat().st_size > 0
    assert sorted(p.name for p in (sal / "capturas").iterdir()) == CAPTURAS
    assert not (ej / "preparado").exists()

    html = (sal / "guia.html").read_text(encoding="utf-8")
    assert not re.search(r"""src\s*=\s*["'](?!data:)""", html), "el html debe ser autocontenido"
    assert html.count("data:image/") == len(CAPTURAS)

    with zipfile.ZipFile(sal / "guia.docx") as z:
        medios = [n for n in z.namelist() if n.startswith("word/media/")]
    assert len(medios) == len(CAPTURAS)

    md = (sal / "guia.md").read_text(encoding="utf-8")
    for nombre in CAPTURAS:
        assert f"capturas/{nombre}" in md


@pytest.mark.skipif(importlib.util.find_spec("claude_real_video") is None, reason="falta claude_real_video")
def test_ejemplo_preparado_sin_voz(tmp_path):
    from fotograma.ejemplo import crear_ejemplo

    hechos = crear_ejemplo(tmp_path / "ej", narrar=False, preparar=True)
    prep = tmp_path / "ej" / "preparado"
    assert hechos["indice"] == prep / "INDICE.md"
    assert (prep / "INDICE.md").is_file()
    frames = leer_datos(prep / "crv" / "frames.json")["frames"]
    assert len(frames) >= 3
    assert not (prep / "transcripcion.json").exists()  # sin voz no se transcribe
    assert (tmp_path / "ej" / "salida" / "guia.html").is_file()


def test_capturar_por_cli_aparece_en_el_indice(tmp_path, capsys):
    from fotograma.sintetico import generar_video

    carpeta = tmp_path / "v"
    carpeta.mkdir()
    pantallas = generar_video(carpeta, narrar=False)
    video = carpeta / pantallas["video"]
    salida = tmp_path / "prep"
    assert cli.main(["capturar", str(video), str(salida), "--en", "2", "--en", "0:06",
                     "--motivo", "prueba"]) == 0
    out = capsys.readouterr().out
    assert "2 cuadros" in out
    assert sorted(p.name for p in (salida / "momentos").glob("*.png")) == [
        "momento_00002000.png", "momento_00006000.png"]
    assert (salida / "INDICE.md").is_file()
    tramos = "".join(p.read_text(encoding="utf-8") for p in (salida / "tramos").glob("*.md"))
    assert "momento: prueba" in tramos
