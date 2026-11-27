"""INDICE.md, tramos/ y hojas/ de contacto a partir de la transcripcion y las capturas.

Por que asi (medido en la herramienta de la que sale esta):
- Lo dicho se reparte por PALABRA, no por segmento: los segmentos de whisper duran unos 30 s y
  casarian mal con capturas cada pocos segundos. Cada captura lleva las palabras cuyo inicio cae en
  [su segundo, el de la siguiente).
- Las capturas se ORDENAN por timestamp_sec: con mas de 999 crv las escribe en orden de nombre
  (frame_100, frame_1000, frame_101) y el orden del archivo no es el orden del tiempo.
- Palabras con prob < 0.5 van entre corchetes; mas de `hueco` s sin captura se marca HUECO.
- Tramos de `minutos_tramo` minutos: con videos largos se analiza un tramo por subagente en vez
  de leer una tabla de miles de filas.
- Hojas de contacto (por_hoja capturas, 3 columnas de 640 px): recorrer el video de un vistazo
  antes de abrir cada captura a tamano completo.
"""
from __future__ import annotations

import math
import shutil
from pathlib import Path

from .util import FotogramaError, corto, leer_datos

COLUMNAS, ANCHO = 3, 640
PROB_MINIMA = 0.5
PALABRAS_RESUMEN = 12


def _cargar_transcripcion(salida: Path) -> dict | None:
    ruta = salida / "transcripcion.json"
    if not ruta.is_file():
        return None
    datos = leer_datos(ruta)
    if not isinstance(datos, dict):
        raise FotogramaError(f"{ruta}: formato no valido")
    return datos


def _palabras(tr: dict | None) -> list[dict]:
    """Lista plana de palabras con inicio y prob, ordenada por inicio.

    Si un segmento no trae palabras, se reparte su texto con el inicio del segmento (prob 1).
    """
    if not tr:
        return []
    out = []
    for s in tr.get("segmentos", []):
        pal = s.get("palabras") or []
        if pal:
            out.extend({"inicio": float(p["inicio"]), "palabra": str(p["palabra"]),
                        "prob": float(p.get("prob", 1.0))} for p in pal)
        else:
            out.extend({"inicio": float(s["inicio"]), "palabra": w, "prob": 1.0}
                       for w in str(s.get("texto", "")).split())
    out.sort(key=lambda p: p["inicio"])
    return out


def _cargar_capturas(salida: Path) -> list[dict]:
    """Capturas de todas las carpetas crv*/ y de momentos/, ordenadas por tiempo."""
    caps: list[dict] = []
    vistos: set[tuple] = set()
    for carpeta in sorted(salida.glob("crv*")):
        ruta = carpeta / "frames.json"
        if not (carpeta.is_dir() and ruta.is_file()):
            continue
        datos = leer_datos(ruta)
        for f in (datos.get("frames", []) if isinstance(datos, dict) else []):
            t = float(f["timestamp_sec"])
            clave = (carpeta.name, round(t, 3))
            if clave in vistos:
                continue
            vistos.add(clave)
            caps.append({"t": t, "motivo": str(f.get("selection_reason") or ""),
                         "nombre": f["file"], "rel": f"{carpeta.name}/frames/{f['file']}",
                         "ruta": carpeta / "frames" / f["file"]})
    ruta = salida / "momentos" / "momentos.json"
    if ruta.is_file():
        datos = leer_datos(ruta)
        for m in (datos.get("momentos", []) if isinstance(datos, dict) else []):
            motivo = m.get("motivo")
            caps.append({"t": float(m["segundo"]),
                         "motivo": f"momento: {motivo}" if motivo else "momento",
                         "nombre": m["archivo"], "rel": f"momentos/{m['archivo']}",
                         "ruta": salida / "momentos" / m["archivo"]})
    caps.sort(key=lambda c: c["t"])  # estable: a igual tiempo conserva el orden de carga
    for i, c in enumerate(caps, 1):
        c["n"] = i
    return caps


def _dicho(palabras: list[dict], desde: float, hasta: float) -> str:
    partes = [p["palabra"] if p["prob"] >= PROB_MINIMA else f"[{p['palabra']}]"
              for p in palabras if desde <= p["inicio"] < hasta]
    return " ".join(partes).replace("|", "/")


def _hojas(salida: Path, caps: list[dict], por_hoja: int) -> list[str]:
    from PIL import Image, ImageDraw

    destino = salida / "hojas"
    if destino.is_dir():
        for viejo in destino.glob("hoja_*.jpg"):
            viejo.unlink()
    if not caps:
        return []
    destino.mkdir(parents=True, exist_ok=True)
    nombres = []
    for n, i in enumerate(range(0, len(caps), por_hoja), 1):
        celdas = []
        for c in caps[i:i + por_hoja]:
            try:
                with Image.open(c["ruta"]) as im:
                    im = im.convert("RGB")
                    im = im.resize((ANCHO, max(1, int(im.height * ANCHO / im.width))))
            except OSError:
                im = Image.new("RGB", (ANCHO, ANCHO * 9 // 16), (200, 200, 200))
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 200, 20], fill="black")
            d.text((4, 4), f"#{c['n']}  {corto(c['t'])}", fill="yellow")
            celdas.append(im)
        alto = max(im.height for im in celdas)
        filas = (len(celdas) + COLUMNAS - 1) // COLUMNAS
        hoja = Image.new("RGB", (ANCHO * COLUMNAS, alto * filas), "white")
        for k, im in enumerate(celdas):
            hoja.paste(im, ((k % COLUMNAS) * ANCHO, (k // COLUMNAS) * alto))
        nombre = f"hoja_{n:03d}.jpg"
        hoja.save(destino / nombre, quality=80)
        nombres.append(nombre)
    return nombres


def _texto_tramo(num: int, desde: float, hasta: float, caps: list[dict], todas: list[dict],
                 palabras: list[dict], tr: dict | None, hueco: float, por_hoja: int,
                 duracion: float) -> str:
    L = [f"# Tramo {num:02d}: {corto(desde)} a {corto(hasta)}", ""]
    if caps:
        L += ["| # | Tiempo | Motivo | Captura | Lo que se dice hasta la siguiente captura |",
              "|---|---|---|---|---|"]
        for c in caps:
            pos = c["n"] - 1
            fin = todas[pos + 1]["t"] if pos + 1 < len(todas) else None
            ini = -math.inf if pos == 0 else c["t"]
            dicho = _dicho(palabras, ini, math.inf if fin is None else fin)
            lapso = (duracion if fin is None else fin) - c["t"]
            marca = f" **HUECO {lapso:.0f} s**" if lapso > hueco else ""
            hoja = f"hoja_{pos // por_hoja + 1:03d}.jpg"
            motivo = c["motivo"].replace("|", "/")
            L.append(f"| {c['n']} | {corto(c['t'])} | {motivo} | [{c['nombre']}](../{c['rel']}) "
                     f"([{hoja}](../hojas/{hoja})) | {dicho}{marca} |")
        L.append("")
        return "\n".join(L)
    if todas:
        L += ["Sin capturas en este tramo.", ""]
    segs = [s for s in (tr or {}).get("segmentos", []) if desde <= float(s["inicio"]) < hasta]
    if segs:
        L += [f"[{corto(float(s['inicio']))}] {str(s['texto']).strip()}  " for s in segs]
    else:
        L.append("Sin transcripcion en este tramo.")
    L.append("")
    return "\n".join(L)


def generar_indice(salida, minutos_tramo: float = 5, hueco: float = 15, por_hoja: int = 12) -> dict:
    """Escribe INDICE.md, tramos/ y hojas/ en `salida`. Devuelve {"capturas", "tramos", "hojas"}."""
    salida = Path(salida)
    if not salida.is_dir():
        raise FotogramaError(f"No existe la carpeta {salida}")
    if minutos_tramo <= 0 or por_hoja < 1:
        raise FotogramaError("minutos_tramo debe ser mayor que 0 y por_hoja al menos 1")
    tr = _cargar_transcripcion(salida)
    caps = _cargar_capturas(salida)
    if tr is None and not caps:
        raise FotogramaError(
            f"En {salida} no hay transcripcion.json ni capturas (crv*/frames.json, momentos/). "
            "Corre antes 'fotograma transcribir' o 'fotograma capturas'."
        )
    palabras = _palabras(tr)
    duracion = float(tr.get("duracion") or 0) if tr else 0.0
    if not duracion and caps:
        duracion = caps[-1]["t"]
    if not duracion and palabras:
        duracion = palabras[-1]["inicio"]

    largo = minutos_tramo * 60
    n_tramos = max(1, math.ceil(duracion / largo))
    nombres_hojas = _hojas(salida, caps, por_hoja)

    carpeta_tramos = salida / "tramos"
    if carpeta_tramos.is_dir():
        shutil.rmtree(carpeta_tramos)
    carpeta_tramos.mkdir(parents=True)

    filas = []
    for k in range(n_tramos):
        desde, hasta = k * largo, min((k + 1) * largo, duracion)
        ultimo = k == n_tramos - 1
        en_tramo = [c for c in caps if c["t"] >= desde and (ultimo or c["t"] < (k + 1) * largo)]
        limite = math.inf if ultimo else (k + 1) * largo
        pal = [p for p in palabras if desde <= p["inicio"] < limite]
        if pal:
            empieza = " ".join(p["palabra"] for p in pal[:PALABRAS_RESUMEN]).replace("|", "/")
        else:
            segs = [s for s in (tr or {}).get("segmentos", []) if desde <= float(s["inicio"]) < limite]
            empieza = " ".join(str(segs[0]["texto"]).split()[:PALABRAS_RESUMEN]) if segs else ""
        texto = _texto_tramo(k + 1, desde, hasta, en_tramo, caps, palabras, tr, hueco, por_hoja,
                             duracion)
        nombre = f"tramo_{k + 1:02d}.md"
        (carpeta_tramos / nombre).write_text(texto, encoding="utf-8", newline="\n")
        filas.append(f"| {k + 1} | {corto(desde)} | {corto(hasta)} | {len(en_tramo)} | {len(pal)} | "
                     f"{empieza} | [tramos/{nombre}](tramos/{nombre}) |")

    titulo = (tr or {}).get("video") or salida.resolve().name
    L = [f"# Indice: {titulo}", "", f"- Duracion: {corto(duracion)}"]
    if caps:
        L.append(f"- Capturas: {len(caps)} (cambio de pantalla en `crv*/frames/` y cuadros exactos en `momentos/`)")
    else:
        L.append("- Capturas: ninguna todavia (solo transcripcion)")
    if tr:
        L.append(f"- Transcripcion: `transcripcion.txt` / `.json` / `.srt` (faster-whisper {tr.get('modelo', '?')}, local)")
    else:
        L.append("- Transcripcion: ninguna todavia (solo capturas)")
    if nombres_hojas:
        L.append(f"- Hojas de contacto: {len(nombres_hojas)} en `hojas/`, {por_hoja} capturas cada una")
    L += [
        f"- `HUECO`: mas de {hueco:g} s sin captura; si lo dicho ahi importa, sacar el cuadro con "
        "`fotograma capturar`.",
        "- Las palabras entre corchetes tienen confianza baja (< 0.5) en la transcripcion.",
        "",
        "| Tramo | Desde | Hasta | Capturas | Palabras | Empieza con... | Detalle |",
        "|---|---|---|---|---|---|---|",
        *filas,
        "",
        "Con videos largos se analiza un tramo por subagente: cada `tramos/tramo_NN.md` es "
        "independiente y la numeracion de capturas (#) es global.",
        "",
    ]
    (salida / "INDICE.md").write_text("\n".join(L), encoding="utf-8", newline="\n")
    return {"capturas": len(caps), "tramos": n_tramos, "hojas": len(nombres_hojas)}
