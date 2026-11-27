"""Exportador a HTML autocontenido (guia.html).

Un solo archivo: imagenes en base64, CSS embebido, sin JS ni fuentes externas, para
poder enviarlo por correo o abrirlo sin conexion. Todo el texto se escapa.
"""
from __future__ import annotations

import base64
import html
from pathlib import Path

from .texto import a_html

_CSS = """
:root{--fondo:#f6f7f9;--hoja:#fff;--texto:#1f2933;--suave:#617080;--borde:#d9dee5;
--acento:#2563eb;--aviso-fondo:#fff7e0;--aviso-borde:#f0b429;--codigo:#eef1f5}
@media (prefers-color-scheme:dark){:root{--fondo:#12161b;--hoja:#1b2128;--texto:#e6e9ee;
--suave:#9aa6b4;--borde:#303943;--acento:#4a7fe0;--aviso-fondo:#3a3116;--aviso-borde:#b8891a;
--codigo:#262e37}}
*{box-sizing:border-box}
body{margin:0;background:var(--fondo);color:var(--texto);line-height:1.6;
font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
main{max-width:900px;margin:0 auto;padding:32px 24px 64px;background:var(--hoja)}
h1{font-size:2rem;margin:0 0 4px;line-height:1.2}
.subtitulo{font-size:1.15rem;color:var(--suave);margin:0}
.meta{color:var(--suave);font-size:.9rem;margin:8px 0 24px}
h2.seccion{margin:48px 0 8px;padding-bottom:6px;border-bottom:2px solid var(--borde);font-size:1.4rem}
nav.indice{margin:24px 0;padding:12px 20px;border:1px solid var(--borde);border-radius:8px}
nav.indice h2{font-size:1rem;margin:0 0 6px;color:var(--suave);text-transform:uppercase;letter-spacing:.05em}
nav.indice ol{margin:0;padding-left:0;list-style:none;columns:2}
nav.indice a{color:var(--acento);text-decoration:none}
nav.indice a:hover{text-decoration:underline}
nav.indice li{break-inside:avoid;padding:2px 0}
.paso{margin:36px 0;break-inside:avoid;page-break-inside:avoid}
.paso-cabecera{display:flex;align-items:center;gap:14px;margin-bottom:8px}
.numero{flex:none;width:2.4rem;height:2.4rem;border-radius:50%;background:var(--acento);color:#fff;
display:flex;align-items:center;justify-content:center;font-weight:700;font-size:1.1rem}
.paso h3{margin:0;font-size:1.25rem;line-height:1.3}
code{background:var(--codigo);padding:1px 5px;border-radius:4px;font-family:Consolas,Menlo,monospace;font-size:.92em}
.nota{margin:12px 0;padding:10px 14px;background:var(--aviso-fondo);border-left:4px solid var(--aviso-borde);
border-radius:4px}
.nota p{margin:4px 0}
figure{margin:16px 0;text-align:center}
figure img{max-width:100%;height:auto;border:1px solid var(--borde);border-radius:6px;
box-shadow:0 1px 4px rgba(0,0,0,.12)}
figcaption{margin-top:6px;font-size:.85rem;color:var(--suave);font-style:italic}
@media print{body{background:#fff;color:#000}main{max-width:none;padding:0}
figure img{box-shadow:none}.paso,figure{break-inside:avoid;page-break-inside:avoid}
nav.indice a{color:inherit}}
"""


def _data_uri(ruta: Path) -> str:
    datos = base64.b64encode(Path(ruta).read_bytes()).decode("ascii")
    return f"data:image/png;base64,{datos}"


def _ancla(numero: int) -> str:
    return f"paso-{numero}"


def exportar(doc: dict, salida: Path) -> Path:
    """Escribe guia.html en salida y devuelve su ruta."""
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    esc = html.escape
    bloques = doc.get("bloques", [])
    p: list[str] = ["<header>", f"<h1>{esc(doc['titulo'])}</h1>"]
    if doc.get("subtitulo"):
        p.append(f'<p class="subtitulo">{esc(doc["subtitulo"])}</p>')
    meta = [m for m in (doc.get("autor"), doc.get("fecha")) if m]
    if meta:
        p.append(f'<p class="meta">{esc(" | ".join(meta))}</p>')
    p.append("</header>")
    if doc.get("introduccion"):
        p.append(f'<section class="introduccion">{a_html(doc["introduccion"])}</section>')

    pasos = [b for b in bloques if b["tipo"] == "paso"]
    if pasos:
        p.append('<nav class="indice"><h2>Contenido</h2><ol>')
        for b in pasos:
            p.append(f'<li><a href="#{_ancla(b["numero"])}">Paso {b["numero"]}. {esc(b["titulo"])}</a></li>')
        p.append("</ol></nav>")

    for b in bloques:
        if b["tipo"] == "seccion":
            p.append(f'<h2 class="seccion">{esc(b["titulo"])}</h2>')
            continue
        p.append(f'<article class="paso" id="{_ancla(b["numero"])}">')
        p.append(
            f'<div class="paso-cabecera"><span class="numero">{b["numero"]}</span>'
            f'<h3>{esc(b["titulo"])}</h3></div>'
        )
        if b.get("texto"):
            p.append(a_html(b["texto"]))
        if b.get("nota"):
            p.append(f'<aside class="nota"><p><strong>Nota:</strong></p>{a_html(b["nota"])}</aside>')
        for c in b.get("capturas", []):
            pie = c.get("pie") or ""
            alt = esc(pie or f"Captura del paso {b['numero']}")
            leyenda = esc(pie)
            if c.get("tiempo"):
                leyenda = f"{leyenda} (video {esc(c['tiempo'])})" if pie else f"Video {esc(c['tiempo'])}"
            p.append(f'<figure><img src="{_data_uri(c["archivo"])}" alt="{alt}">')
            if leyenda:
                p.append(f"<figcaption>{leyenda}</figcaption>")
            p.append("</figure>")
        p.append("</article>")

    cuerpo = "\n".join(p)
    pagina = (
        '<!DOCTYPE html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(doc['titulo'])}</title>\n<style>{_CSS}</style>\n</head>\n"
        f"<body>\n<main>\n{cuerpo}\n</main>\n</body>\n</html>\n"
    )
    ruta = salida / "guia.html"
    ruta.write_text(pagina, encoding="utf-8", newline="\n")
    return ruta
