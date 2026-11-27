"""Exportador a markdown (guia.md).

Las imagenes se referencian con la ruta relativa porque ya estan en salida/capturas;
asi el archivo se abre en cualquier visor sin copiar nada.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path


def _ancla(titulo: str) -> str:
    """Ancla estilo GitHub: minusculas, sin signos, espacios a guiones."""
    s = unicodedata.normalize("NFC", titulo).lower()
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"\s", "-", s.strip())


def _escapar_pie(texto: str) -> str:
    return texto.replace("[", "\\[").replace("]", "\\]")


def exportar(doc: dict, salida: Path) -> Path:
    """Escribe guia.md en salida y devuelve su ruta."""
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    l: list[str] = [f"# {doc['titulo']}", ""]
    if doc.get("subtitulo"):
        l += [f"*{doc['subtitulo']}*", ""]
    meta = [m for m in (doc.get("autor"), doc.get("fecha")) if m]
    if meta:
        l += [" | ".join(meta), ""]
    if doc.get("introduccion"):
        l += [doc["introduccion"].strip(), ""]

    bloques = doc.get("bloques", [])
    indice = []
    for b in bloques:
        if b["tipo"] == "paso":
            t = f"Paso {b['numero']}. {b['titulo']}"
            indice.append(f"- [{t}](#{_ancla(t)})")
    if indice:
        l += ["## Contenido", ""] + indice + [""]

    for b in bloques:
        if b["tipo"] == "seccion":
            l += [f"## {b['titulo']}", ""]
            continue
        l += [f"### Paso {b['numero']}. {b['titulo']}", ""]
        if b.get("texto"):
            l += [b["texto"].strip(), ""]
        if b.get("nota"):
            nota = b["nota"].strip().split("\n")
            l.append(f"> **Nota:** {nota[0]}")
            l += [f"> {x}" if x.strip() else ">" for x in nota[1:]]
            l.append("")
        for c in b.get("capturas", []):
            pie = c.get("pie") or ""
            l += [f"![{_escapar_pie(pie)}]({c['relativa']})", ""]
            tiempo = c.get("tiempo")
            if pie and tiempo:
                l += [f"*{pie} (video {tiempo})*", ""]
            elif pie:
                l += [f"*{pie}*", ""]
            elif tiempo:
                l += [f"*Video {tiempo}*", ""]
    ruta = salida / "guia.md"
    ruta.write_text("\n".join(l).rstrip() + "\n", encoding="utf-8", newline="\n")
    return ruta
