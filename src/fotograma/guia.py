"""Carga una guia (YAML o JSON), saca y anota sus capturas y la exporta.

El archivo de la guia es lo unico que escribe el modelo o la persona: que pasos hay, de que segundo
del video sale cada captura (o de que imagen), como se recorta y que se dibuja encima. Esta parte
lo valida entero antes de hacer nada (para que un error de escritura no deje media guia), saca los
cuadros con ffmpeg, los anota con anotar.py y entrega el "documento resuelto" (docs/diseno.md 4.6)
a los exportadores.

Las claves desconocidas son error y no se ignoran: un "anotacion" mal escrito por "anotaciones"
dejaria la captura sin dibujar sin que nadie se entere.
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from fotograma import anotar
from fotograma.util import (FotogramaError, buscar_programa, corto, duracion_video, leer_datos,
                            parse_tiempo)

CLAVES_GUIA = {"titulo", "subtitulo", "autor", "fecha", "video", "introduccion", "estilo", "pasos"}
CLAVES_ESTILO = {"color", "grosor", "ancho_max"}
CLAVES_CAPTURA = {"tiempo", "imagen", "recorte", "anotaciones", "pie"}
CLAVES_PASO = {"titulo", "texto", "nota", "capturas"} | CLAVES_CAPTURA
FORMATOS = ("md", "html", "docx")
ANCHO_MAX_DEFECTO = 1600


def _texto(valor) -> str | None:
    if valor is None:
        return None
    return str(valor).strip() or None


def cargar_guia(ruta: str | Path) -> dict:
    """Lee la guia y la normaliza: cada paso queda con su lista 'capturas'.

    No valida a fondo (eso es validar_guia); solo exige la forma minima para poder normalizar.
    """
    ruta = Path(ruta)
    datos = leer_datos(ruta)
    if not isinstance(datos, dict):
        raise FotogramaError(f"{ruta}: la guia debe ser un objeto con 'titulo' y 'pasos'.")
    pasos = datos.get("pasos")
    if not isinstance(pasos, list):
        raise FotogramaError(f"{ruta}: 'pasos' debe ser una lista.")

    normalizados = []
    for i, p in enumerate(pasos, 1):
        if not isinstance(p, dict):
            raise FotogramaError(f"{ruta}: la entrada {i} de 'pasos' no es un objeto.")
        if "seccion" in p:
            normalizados.append({"seccion": p.get("seccion"), "_extra": sorted(set(p) - {"seccion"}), "_n": i})
            continue
        paso = dict(p)
        atajo = {k: paso.pop(k) for k in list(paso) if k in CLAVES_CAPTURA}
        paso["_atajo_y_capturas"] = bool(atajo) and "capturas" in paso
        if "capturas" not in paso:
            paso["capturas"] = [atajo] if ("tiempo" in atajo or "imagen" in atajo) else []
            paso["_atajo_sin_origen"] = bool(atajo) and not paso["capturas"]
        paso["_n"] = i
        normalizados.append(paso)

    guia = dict(datos)
    guia["pasos"] = normalizados
    guia["_ruta"] = ruta
    return guia


def _es_par(v) -> bool:
    return isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(n, (int, float)) for n in v)


def _validar_captura(c, donde: str, base: Path, video: Path | None,
                     duracion: float | None = None) -> list[str]:
    errores = []
    if not isinstance(c, dict):
        return [f"{donde}: la captura debe ser un objeto con 'tiempo' o 'imagen'."]
    extra = set(c) - CLAVES_CAPTURA
    if extra:
        errores.append(f"{donde}: claves desconocidas {sorted(extra)} (validas: {sorted(CLAVES_CAPTURA)}).")
    if ("tiempo" in c) == ("imagen" in c):
        errores.append(f"{donde}: lleva 'tiempo' o 'imagen', exactamente uno de los dos.")
    if "tiempo" in c:
        try:
            segundo = parse_tiempo(c["tiempo"])
            if duracion is not None and segundo > duracion:
                errores.append(f"{donde}: el tiempo {c['tiempo']} pasa de la duracion del video "
                               f"({duracion:.2f} s).")
        except FotogramaError as e:
            errores.append(f"{donde}: {e}")
        if video is None:
            errores.append(f"{donde}: usa 'tiempo' pero la guia no tiene 'video'.")
    if "imagen" in c and not (base / str(c["imagen"])).is_file():
        errores.append(f"{donde}: no existe la imagen {c['imagen']} (relativa a {base}).")
    rec = c.get("recorte")
    if rec is not None and not (
        isinstance(rec, (list, tuple)) and len(rec) == 4
        and all(isinstance(n, (int, float)) for n in rec) and rec[2] > 0 and rec[3] > 0
    ):
        errores.append(f"{donde}: 'recorte' debe ser [x, y, ancho, alto] con ancho y alto > 0.")
    anots = c.get("anotaciones")
    if anots is not None:
        if not isinstance(anots, list):
            errores.append(f"{donde}: 'anotaciones' debe ser una lista.")
        else:
            errores.extend(f"{donde}: {e}" for e in anotar.validar_anotaciones(anots))
    return errores


def validar_guia(guia: dict, base: Path | None = None) -> list[str]:
    """Todos los errores de la guia a la vez, legibles. Lista vacia si esta bien."""
    base = Path(base) if base else Path(guia["_ruta"]).parent
    errores = []
    extra = {k for k in guia if not k.startswith("_")} - CLAVES_GUIA
    if extra:
        errores.append(f"Claves desconocidas en la guia: {sorted(extra)} (validas: {sorted(CLAVES_GUIA)}).")
    if not _texto(guia.get("titulo")):
        errores.append("Falta 'titulo'.")
    estilo = guia.get("estilo") or {}
    if not isinstance(estilo, dict):
        errores.append("'estilo' debe ser un objeto.")
    else:
        extra = set(estilo) - CLAVES_ESTILO
        if extra:
            errores.append(f"Claves desconocidas en 'estilo': {sorted(extra)} (validas: {sorted(CLAVES_ESTILO)}).")
        if "color" in estilo:
            errores.extend(f"estilo: {e}" for e in anotar.validar_anotaciones(
                [{"tipo": "recuadro", "caja": [0, 0, 1, 1], "color": estilo["color"]}]))
        for k in ("grosor", "ancho_max"):
            if k in estilo and not (isinstance(estilo[k], (int, float)) and estilo[k] > 0):
                errores.append(f"estilo: '{k}' debe ser un numero mayor que 0.")

    video, duracion = None, None
    if guia.get("video"):
        video = base / str(guia["video"])
        if not video.is_file():
            errores.append(f"No existe el video {guia['video']} (relativo a {base}). Si es el ejemplo "
                           "del repo, generalo antes con 'fotograma ejemplo <carpeta>'.")
        elif buscar_programa("ffprobe"):
            try:
                duracion = duracion_video(video)
            except FotogramaError as e:
                errores.append(str(e))

    pasos_reales = [p for p in guia["pasos"] if "seccion" not in p]
    if not pasos_reales:
        errores.append("La guia no tiene ningun paso.")
    for p in guia["pasos"]:
        n = p["_n"]
        if "seccion" in p:
            if not _texto(p["seccion"]):
                errores.append(f"Entrada {n}: 'seccion' vacia.")
            if p["_extra"]:
                errores.append(f"Entrada {n}: una seccion solo lleva 'seccion' (sobra {p['_extra']}).")
            continue
        donde = f"Paso de la entrada {n} ({_texto(p.get('titulo')) or 'sin titulo'})"
        extra = {k for k in p if not k.startswith("_")} - CLAVES_PASO
        if extra:
            errores.append(f"{donde}: claves desconocidas {sorted(extra)} (validas: {sorted(CLAVES_PASO)}).")
        if not _texto(p.get("titulo")):
            errores.append(f"{donde}: falta 'titulo'.")
        if p.get("_atajo_y_capturas"):
            errores.append(f"{donde}: usa 'capturas' o el atajo (tiempo/imagen/recorte/anotaciones/pie), no los dos.")
        if p.get("_atajo_sin_origen"):
            errores.append(f"{donde}: tiene recorte/anotaciones/pie pero ni 'tiempo' ni 'imagen'.")
        if not isinstance(p.get("capturas"), list):
            errores.append(f"{donde}: 'capturas' debe ser una lista.")
            continue
        for k, c in enumerate(p["capturas"], 1):
            errores.extend(_validar_captura(c, f"{donde}, captura {k}", base, video, duracion))
    return errores


def _cuadro(video: Path, segundo: float, cache: Path) -> Path:
    """Saca (o reutiliza) el cuadro del segundo pedido a resolucion nativa.

    La cache va en una subcarpeta por video (ruta, tamano y fecha): si la guia cambia de video,
    aunque el nuevo sea mas antiguo, no se reutilizan cuadros del anterior.
    """
    from fotograma import cuadros

    info = video.stat()
    firma = f"{video.resolve()}|{info.st_size}|{info.st_mtime_ns}".encode("utf-8")
    destino = cache / hashlib.sha1(firma).hexdigest()[:12] / f"t_{segundo:010.3f}.png"
    if destino.is_file():
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    return Path(cuadros.extraer_cuadro(video, segundo, destino))


def resolver(guia: dict, salida: Path, avisos: list[str] | None = None) -> dict:
    """Saca, anota y guarda cada captura; devuelve el documento resuelto (diseno.md 4.6).

    Todo se dibuja en una carpeta temporal que solo al final reemplaza a capturas/: si algo falla a
    medias, la guia anterior queda entera y con sus imagenes.
    """
    base = Path(guia["_ruta"]).parent
    estilo = dict(guia.get("estilo") or {})
    ancho_max = estilo.pop("ancho_max", ANCHO_MAX_DEFECTO)
    video = base / str(guia["video"]) if guia.get("video") else None
    final_dir = salida / "capturas"
    carpeta = salida / ".capturas_nuevas"
    if carpeta.exists():
        shutil.rmtree(carpeta)
    carpeta.mkdir(parents=True)

    bloques, numero = [], 0
    for p in guia["pasos"]:
        if "seccion" in p:
            bloques.append({"tipo": "seccion", "titulo": _texto(p["seccion"])})
            continue
        numero += 1
        capturas = []
        for k, c in enumerate(p["capturas"], 1):
            nombre = f"paso-{numero:02d}-{k}.png"
            try:
                if "tiempo" in c:
                    segundo = parse_tiempo(c["tiempo"])
                    origen, tiempo = _cuadro(video, segundo, salida / ".cuadros"), corto(segundo)
                else:
                    origen, tiempo = base / str(c["imagen"]), None
                with Image.open(origen) as im:
                    im.load()
                    anots = c.get("anotaciones") or []
                    if avisos is not None:
                        avisos.extend(
                            f"Paso {numero}, captura {k}: {e}"
                            for e in anotar.validar_anotaciones(anots, im.width, im.height,
                                                                recorte=c.get("recorte"))
                        )
                    imagen_final = anotar.renderizar(im, anots, c.get("recorte"), estilo, ancho_max)
                imagen_final.save(carpeta / nombre, optimize=True)
            except (FotogramaError, OSError, UnidentifiedImageError) as e:
                shutil.rmtree(carpeta, ignore_errors=True)
                raise FotogramaError(f"Paso {numero}, captura {k}: {e}") from None
            capturas.append({"archivo": final_dir / nombre, "relativa": f"capturas/{nombre}",
                             "pie": _texto(c.get("pie")), "tiempo": tiempo})
        bloques.append({"tipo": "paso", "numero": numero, "titulo": _texto(p.get("titulo")),
                        "texto": _texto(p.get("texto")), "nota": _texto(p.get("nota")),
                        "capturas": capturas})

    if final_dir.exists():
        shutil.rmtree(final_dir)
    carpeta.rename(final_dir)
    return {k: _texto(guia.get(k)) for k in ("titulo", "subtitulo", "autor", "fecha", "introduccion")} | {
        "bloques": bloques}


def construir_guia(ruta: str | Path, salida: str | Path | None = None,
                   formatos: tuple[str, ...] | list[str] = FORMATOS,
                   avisos: list[str] | None = None) -> dict[str, Path]:
    """Valida, resuelve y exporta. salida por defecto: carpeta 'salida' junto a la guia."""
    ruta = Path(ruta)
    desconocidos = set(formatos) - set(FORMATOS)
    if desconocidos:
        raise FotogramaError(f"Formatos desconocidos: {sorted(desconocidos)} (validos: {', '.join(FORMATOS)}).")
    guia = cargar_guia(ruta)
    errores = validar_guia(guia)
    if errores:
        raise FotogramaError("La guia tiene errores:\n- " + "\n- ".join(errores))
    salida = Path(salida) if salida else ruta.parent / "salida"
    capturas_dir = (salida / "capturas").resolve()
    for p in guia["pasos"]:
        for c in ([] if "seccion" in p else p["capturas"]):
            if "imagen" in c and capturas_dir in (ruta.parent / str(c["imagen"])).resolve().parents:
                raise FotogramaError(
                    f"La imagen {c['imagen']} esta dentro de {capturas_dir}, que se regenera al armar la "
                    "guia y se borraria. Muevela a otra carpeta o usa otra salida (-o).")
    salida.mkdir(parents=True, exist_ok=True)
    doc = resolver(guia, salida, avisos)

    from fotograma.exportar import docx as ex_docx
    from fotograma.exportar import html as ex_html
    from fotograma.exportar import markdown as ex_md

    exportadores = {"md": ex_md.exportar, "html": ex_html.exportar, "docx": ex_docx.exportar}
    return {f: Path(exportadores[f](doc, salida)) for f in FORMATOS if f in formatos}
