"""Exportadores de la guia: markdown, html autocontenido y docx.

Cada modulo expone exportar(doc, salida) -> Path y recibe el documento resuelto
(docs/diseno.md, 4.6). El markdown minimo de los textos se interpreta en texto.py
para que los tres formatos traten igual la negrita, la cursiva, el codigo y las listas.
"""
from __future__ import annotations
