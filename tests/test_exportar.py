"""Pruebas de los exportadores (texto, markdown, html, docx)."""
from __future__ import annotations

import re

import pytest
from docx import Document
from PIL import Image

from fotograma.exportar import docx as exp_docx
from fotograma.exportar import html as exp_html
from fotograma.exportar import markdown as exp_md
from fotograma.exportar import texto


def _png(ruta, tam=(320, 180)):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", tam, (30, 120, 200)).save(ruta)
    return ruta


@pytest.fixture
def doc(tmp_path):
    salida = tmp_path / "salida"
    a = _png(salida / "capturas" / "paso-01-1.png")
    b = _png(salida / "capturas" / "paso-02-1.png", (200, 400))
    return {
        "titulo": "Guia <b>de prueba</b>",
        "subtitulo": "Sub",
        "autor": "Equipo",
        "fecha": "2026-11-26",
        "introduccion": "Hola **mundo**.\n\n- uno\n- dos",
        "bloques": [
            {"tipo": "seccion", "titulo": "Preparacion"},
            {"tipo": "paso", "numero": 1, "titulo": "Abrir <script>x</script>",
             "texto": "Pulsa **Nueva tarea** y *espera* con `ok`.",
             "nota": "Si no ves el boton, recarga.",
             "capturas": [{"archivo": a, "relativa": "capturas/paso-01-1.png",
                           "pie": "Pantalla <i>inicial</i>", "tiempo": "00:00:04"}]},
            {"tipo": "paso", "numero": 2, "titulo": "Solo texto", "texto": None, "nota": None,
             "capturas": []},
            {"tipo": "paso", "numero": 3, "titulo": "Alta", "texto": "1. a\n2. b", "nota": None,
             "capturas": [{"archivo": b, "relativa": "capturas/paso-02-1.png",
                           "pie": None, "tiempo": None}]},
        ],
    }


def test_bloques_casos():
    bs = texto.bloques("Uno\ndos\n\nOtro **fuerte** y *suave* y `cod`\n\n- a\n- b\n\n1. x\n2. y")
    assert [b["tipo"] for b in bs] == ["parrafo", "parrafo", "lista", "lista_num"]
    assert bs[0]["runs"][0][0] == "Uno dos"
    runs = bs[1]["runs"]
    assert ("fuerte", {"negrita": True, "cursiva": False, "codigo": False}) in runs
    assert ("suave", {"negrita": False, "cursiva": True, "codigo": False}) in runs
    assert ("cod", {"negrita": False, "cursiva": False, "codigo": True}) in runs
    assert len(bs[2]["items"]) == 2 and len(bs[3]["items"]) == 2
    assert texto.bloques(None) == [] and texto.bloques("  \n") == []


def test_a_html_escapa():
    s = texto.a_html("<script>alert(1)</script> **b**")
    assert "<script>" not in s
    assert "&lt;script&gt;" in s and "<strong>b</strong>" in s


def test_markdown(doc, tmp_path):
    ruta = exp_md.exportar(doc, tmp_path / "salida")
    t = ruta.read_text(encoding="utf-8")
    assert ruta.name == "guia.md"
    assert "## Preparacion" in t
    assert "### Paso 1. Abrir" in t and "### Paso 2. Solo texto" in t and "### Paso 3. Alta" in t
    assert "> **Nota:** Si no ves el boton, recarga." in t
    assert "(capturas/paso-01-1.png)" in t and "(capturas/paso-02-1.png)" in t
    assert "(video 00:00:04)" in t


def test_markdown_sin_introduccion(doc, tmp_path):
    doc["introduccion"] = None
    assert exp_md.exportar(doc, tmp_path / "salida").exists()


def test_html_autocontenido(doc, tmp_path):
    ruta = exp_html.exportar(doc, tmp_path / "salida")
    t = ruta.read_text(encoding="utf-8")
    assert t.count("data:image/png;base64,") == 2
    assert not re.search(r'src="(?!data:)', t)
    assert "<script" not in t.replace("&lt;script&gt;", "")
    assert "&lt;script&gt;" in t and "&lt;b&gt;de prueba" in t
    assert 'lang="es"' in t and 'charset="utf-8"' in t and "<title>" in t
    assert "prefers-color-scheme" in t and "@media print" in t
    assert "http://" not in t and "https://" not in t


def test_html_sin_introduccion(doc, tmp_path):
    doc["introduccion"] = None
    assert exp_html.exportar(doc, tmp_path / "salida").exists()


def test_docx(doc, tmp_path):
    ruta = exp_docx.exportar(doc, tmp_path / "salida")
    d = Document(str(ruta))
    h1 = [p.text for p in d.paragraphs if p.style.name == "Heading 1"]
    h2 = [p.text for p in d.paragraphs if p.style.name == "Heading 2"]
    assert h1 == ["Preparacion"]
    assert h2[0].startswith("Paso 1. Abrir") and "Paso 2. Solo texto" in h2
    assert len(d.inline_shapes) == 2
    for f in d.inline_shapes:
        assert f.width.cm <= 16.01
    negritas = [r.text for p in d.paragraphs for r in p.runs if r.bold]
    assert "Nueva tarea" in negritas
    assert any(r.font.name == "Consolas" for p in d.paragraphs for r in p.runs)


def test_docx_sin_introduccion(doc, tmp_path):
    doc["introduccion"] = None
    assert exp_docx.exportar(doc, tmp_path / "salida").exists()


def test_docx_no_agranda_imagenes_pequenas(tmp_path):
    from PIL import Image

    chica = tmp_path / "chica.png"
    Image.new("RGB", (96, 48), "white").save(chica)      # 96 ppp: 2,54 x 1,27 cm
    grande = tmp_path / "grande.png"
    Image.new("RGB", (3000, 3000), "white").save(grande)
    ancho, alto = exp_docx._tamano_imagen(chica, 16.0, 20.0)
    assert ancho == pytest.approx(2.54) and alto == pytest.approx(1.27)
    ancho, alto = exp_docx._tamano_imagen(grande, 16.0, 20.0)
    assert ancho == pytest.approx(16.0) and alto == pytest.approx(16.0)
    ancho, alto = exp_docx._tamano_imagen(grande, 30.0, 20.0)  # manda el alto maximo
    assert alto == pytest.approx(20.0) and ancho == pytest.approx(20.0)
