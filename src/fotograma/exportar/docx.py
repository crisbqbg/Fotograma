"""Exportador a Word (guia.docx) con python-docx.

Pensado para imprimir o editar: margenes de 2 cm, imagenes ajustadas al ancho util
sin deformarse, y la nota como parrafo sombreado con borde para que destaque.
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image

from .texto import bloques as bloques_texto

_MAX_ANCHO_CM = 16.0
_MAX_ALTO_CM = 20.0
_EMU_POR_CM = 360000


def _escribir_runs(parrafo, tramos) -> None:
    for t, e in tramos:
        r = parrafo.add_run(t)
        if e["negrita"]:
            r.bold = True
        if e["cursiva"]:
            r.italic = True
        if e["codigo"]:
            r.font.name = "Consolas"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")


def _agregar_texto(d, texto, prefijo: str | None = None) -> list:
    """Agrega parrafos y listas del markdown minimo. Devuelve los parrafos creados.

    Si hay prefijo, se escribe en negrita al inicio del primer parrafo."""
    creados = []
    for b in bloques_texto(texto):
        if b["tipo"] == "parrafo":
            p = d.add_paragraph()
            if prefijo and not creados:
                p.add_run(prefijo).bold = True
            _escribir_runs(p, b["runs"])
            creados.append(p)
        else:
            estilo = "List Bullet" if b["tipo"] == "lista" else "List Number"
            for item in b["items"]:
                p = d.add_paragraph(style=estilo)
                _escribir_runs(p, item)
                creados.append(p)
    return creados


def _decorar_nota(parrafo) -> None:
    """Sombreado amarillo claro y borde izquierdo ambar."""
    ppr = parrafo._p.get_or_add_pPr()
    borde = OxmlElement("w:pBdr")
    izq = OxmlElement("w:left")
    for k, v in (("val", "single"), ("sz", "24"), ("space", "6"), ("color", "F0B429")):
        izq.set(qn(f"w:{k}"), v)
    borde.append(izq)
    ppr.append(borde)
    sombra = OxmlElement("w:shd")
    sombra.set(qn("w:val"), "clear")
    sombra.set(qn("w:color"), "auto")
    sombra.set(qn("w:fill"), "FFF7E0")
    ppr.append(sombra)
    parrafo.paragraph_format.left_indent = Cm(0.4)


def _tamano_imagen(ruta: Path, ancho_max: float, alto_max: float) -> tuple[float, float]:
    """Ancho y alto en cm manteniendo la proporcion."""
    with Image.open(ruta) as im:
        w, h = im.size
    # A 96 ppp: una imagen pequena no se agranda (un recorte chico se pixelaria).
    nat_ancho, nat_alto = w / 96 * 2.54, h / 96 * 2.54
    ancho = min(ancho_max, nat_ancho)
    alto = ancho * h / w
    tope_alto = min(alto_max, nat_alto)
    if alto > tope_alto:
        alto = tope_alto
        ancho = alto * w / h
    return ancho, alto


def exportar(doc: dict, salida: Path) -> Path:
    """Escribe guia.docx en salida y devuelve su ruta."""
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    d = Document()
    s = d.sections[0]
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2)
    ancho_util = min(_MAX_ANCHO_CM, (s.page_width - s.left_margin - s.right_margin) / _EMU_POR_CM)
    alto_util = min(_MAX_ALTO_CM, (s.page_height - s.top_margin - s.bottom_margin) / _EMU_POR_CM - 1.5)

    d.add_heading(doc["titulo"], level=0)
    if doc.get("subtitulo"):
        p = d.add_paragraph()
        p.add_run(doc["subtitulo"]).font.size = Pt(14)
    meta = [m for m in (doc.get("autor"), doc.get("fecha")) if m]
    if meta:
        p = d.add_paragraph()
        p.add_run(" | ".join(meta)).font.size = Pt(10)
    if doc.get("introduccion"):
        _agregar_texto(d, doc["introduccion"])

    for b in doc.get("bloques", []):
        if b["tipo"] == "seccion":
            d.add_heading(b["titulo"], level=1)
            continue
        d.add_heading(f"Paso {b['numero']}. {b['titulo']}", level=2)
        if b.get("texto"):
            _agregar_texto(d, b["texto"])
        if b.get("nota"):
            for p in _agregar_texto(d, b["nota"], prefijo="Nota: "):
                _decorar_nota(p)
        for c in b.get("capturas", []):
            ancho, alto = _tamano_imagen(Path(c["archivo"]), ancho_util, alto_util)
            pie = c.get("pie") or ""
            if c.get("tiempo"):
                pie = f"{pie} (video {c['tiempo']})" if pie else f"Video {c['tiempo']}"
            p = d.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = bool(pie)
            p.add_run().add_picture(str(c["archivo"]), width=Cm(ancho), height=Cm(alto))
            if pie:
                pp = d.add_paragraph()
                pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = pp.add_run(pie)
                r.italic = True
                r.font.size = Pt(9)
    ruta = salida / "guia.docx"
    d.save(str(ruta))
    return ruta
