"""Markdown minimo para los campos texto, nota e introduccion.

Se soporta solo lo necesario (parrafos, listas, negrita, cursiva, codigo) para que
los tres exportadores lo interpreten igual y para que nunca se inyecte HTML crudo.
"""
from __future__ import annotations

import html
import re

Run = tuple[str, dict]

_ITEM = re.compile(r"^\s*(?:(-)|(\d+)\.)\s+(.*)$")
_EN_LINEA = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\*(.+?)\*", re.S)


def _estilo(negrita: bool = False, cursiva: bool = False, codigo: bool = False) -> dict:
    return {"negrita": negrita, "cursiva": cursiva, "codigo": codigo}


def runs(texto: str) -> list[Run]:
    """Divide una linea en tramos (texto, estilo). Dentro de ** ** admite *cursiva*."""
    salida: list[Run] = []
    pos = 0
    for m in _EN_LINEA.finditer(texto):
        if m.start() > pos:
            salida.append((texto[pos:m.start()], _estilo()))
        if m.group(1) is not None:
            salida.append((m.group(1), _estilo(codigo=True)))
        elif m.group(2) is not None:
            for t, e in runs(m.group(2)):
                e = dict(e)
                e["negrita"] = True
                salida.append((t, e))
        else:
            salida.append((m.group(3), _estilo(cursiva=True)))
        pos = m.end()
    if pos < len(texto):
        salida.append((texto[pos:], _estilo()))
    return salida


def bloques(texto: str | None) -> list[dict]:
    """Devuelve bloques {"tipo": "parrafo", "runs": [...]} o
    {"tipo": "lista"|"lista_num", "items": [runs, ...]}."""
    if not texto or not texto.strip():
        return []
    resultado: list[dict] = []
    lineas_parrafo: list[str] = []
    lista: dict | None = None

    def cerrar_parrafo() -> None:
        if lineas_parrafo:
            resultado.append({"tipo": "parrafo", "runs": runs(" ".join(lineas_parrafo))})
            lineas_parrafo.clear()

    for linea in texto.replace("\r\n", "\n").split("\n"):
        if not linea.strip():
            cerrar_parrafo()
            lista = None
            continue
        m = _ITEM.match(linea)
        if m:
            cerrar_parrafo()
            tipo = "lista" if m.group(1) else "lista_num"
            if lista is None or lista["tipo"] != tipo:
                lista = {"tipo": tipo, "items": []}
                resultado.append(lista)
            lista["items"].append(runs(m.group(3).strip()))
        else:
            lista = None
            lineas_parrafo.append(linea.strip())
    cerrar_parrafo()
    return resultado


def runs_a_html(tramos: list[Run]) -> str:
    """Tramos a HTML con todo el texto escapado."""
    partes = []
    for t, e in tramos:
        s = html.escape(t)
        if e["codigo"]:
            s = f"<code>{s}</code>"
        if e["negrita"]:
            s = f"<strong>{s}</strong>"
        if e["cursiva"]:
            s = f"<em>{s}</em>"
        partes.append(s)
    return "".join(partes)


def a_html(texto: str | None) -> str:
    """Texto con markdown minimo a HTML; el HTML crudo del texto queda escapado."""
    salida = []
    for b in bloques(texto):
        if b["tipo"] == "parrafo":
            salida.append(f"<p>{runs_a_html(b['runs'])}</p>")
        else:
            etiqueta = "ul" if b["tipo"] == "lista" else "ol"
            items = "".join(f"<li>{runs_a_html(i)}</li>" for i in b["items"])
            salida.append(f"<{etiqueta}>{items}</{etiqueta}>")
    return "\n".join(salida)
