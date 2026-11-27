"""Linea de comandos de fotograma. 'fotograma <comando> -h' explica cada uno.

Flujo recomendado (ver CLAUDE.md):
  1. fotograma preparar VIDEO SALIDA --solo-transcripcion   (leer transcripcion.txt)
  2. fotograma capturas VIDEO SALIDA --desde 1:30 --hasta 5:00   (solo los tramos que importan)
     o fotograma capturar VIDEO SALIDA --en 95.5 --en 2:10          (cuadros exactos)
  3. fotograma rejilla captura.png   (leer coordenadas para anotar)
  4. escribir guia.yaml y fotograma guia guia.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import UnidentifiedImageError

from fotograma import __version__
from fotograma.util import FotogramaError, leer_datos

TOPE = 150


def _indice(salida: str, minutos_tramo: float) -> None:
    from fotograma.indice import generar_indice

    r = generar_indice(salida, minutos_tramo=minutos_tramo)
    print(f"INDICE.md: {r['capturas']} capturas, {r['tramos']} tramos, {r['hojas']} hojas de contacto "
          f"en {Path(salida) / 'INDICE.md'}")


def _transcribir(a) -> None:
    from fotograma.transcribir import transcribir

    transcribir(a.video, a.salida, modelo=a.modelo, idioma=a.idioma, vocabulario=a.vocabulario,
                hilos=a.hilos, lote=a.lote, dispositivo=a.dispositivo)


def _capturas(a) -> None:
    from fotograma.capturas import capturar_cambios

    carpeta = capturar_cambios(a.video, a.salida, max_capturas=a.max_capturas, ancho=a.ancho,
                               desde=a.desde, hasta=a.hasta, escena=a.escena)
    print(f"Capturas en {carpeta}")


def cmd_doctor(a) -> int:
    from fotograma.doctor import doctor

    return doctor()


def cmd_preparar(a) -> int:
    Path(a.salida).mkdir(parents=True, exist_ok=True)
    if not a.solo_capturas:
        _transcribir(a)
    if not a.solo_transcripcion:
        _capturas(a)
    _indice(a.salida, a.minutos_tramo)
    return 0


def cmd_transcribir(a) -> int:
    _transcribir(a)
    _indice(a.salida, a.minutos_tramo)
    return 0


def cmd_capturas(a) -> int:
    _capturas(a)
    _indice(a.salida, a.minutos_tramo)
    return 0


def cmd_capturar(a) -> int:
    from fotograma.cuadros import extraer_momentos, leer_momentos
    from fotograma.util import parse_tiempo

    momentos = [{"segundo": parse_tiempo(t), "motivo": a.motivo} for t in (a.en or [])]
    if a.momentos:
        momentos += leer_momentos(a.momentos)
    if not momentos:
        raise FotogramaError("Indica al menos un --en <tiempo> o un archivo --momentos.")
    hechos = extraer_momentos(a.video, momentos, a.salida, tope=a.tope)
    print(f"{len(hechos)} cuadros en {Path(a.salida) / 'momentos'}")
    _indice(a.salida, a.minutos_tramo)
    return 0


def cmd_indice(a) -> int:
    _indice(a.salida, a.minutos_tramo)
    return 0


def _requerir_imagen(ruta: Path) -> None:
    if not ruta.is_file():
        raise FotogramaError(f"No existe la imagen {ruta}")


def cmd_rejilla(a) -> int:
    from PIL import Image

    from fotograma.anotar import rejilla

    origen = Path(a.imagen)
    _requerir_imagen(origen)
    destino = Path(a.salida) if a.salida else origen.with_name(f"{origen.stem}.rejilla.png")
    with Image.open(origen) as im:
        ancho, alto = im.size
        rejilla(im, paso=a.paso).save(destino)
    print(f"Rejilla ({ancho}x{alto} px, cada {a.paso} px) en {destino}")
    return 0


_CLAVES_ANOTAR = ("recorte", "anotaciones")


def cmd_anotar(a) -> int:
    """Vista previa de UNA captura: sirve para ajustar coordenadas antes de meterlas en la guia."""
    from PIL import Image

    from fotograma.anotar import renderizar, validar_anotaciones

    datos = leer_datos(a.anotaciones)
    if isinstance(datos, list):
        datos = {"anotaciones": datos}
    if not isinstance(datos, dict):
        raise FotogramaError("El archivo debe ser una lista de anotaciones o {recorte, anotaciones}.")
    desconocidas = sorted(str(k) for k in datos if k not in _CLAVES_ANOTAR)
    if desconocidas:
        raise FotogramaError(
            f"Claves no validas en {a.anotaciones}: {', '.join(desconocidas)}. "
            "Las validas son: recorte, anotaciones."
        )
    origen = Path(a.imagen)
    _requerir_imagen(origen)
    destino = Path(a.salida) if a.salida else origen.with_name(f"{origen.stem}.anotada.png")
    with Image.open(origen) as im:
        im.load()
        anots = datos.get("anotaciones") or []
        for aviso in validar_anotaciones(anots, im.width, im.height, recorte=datos.get("recorte")):
            print(f"AVISO: {aviso}", file=sys.stderr)
        renderizar(im, anots, datos.get("recorte"), None, a.ancho_max).save(destino)
    print(f"Captura anotada en {destino}")
    return 0


def cmd_guia(a) -> int:
    from fotograma.guia import FORMATOS, cargar_guia, construir_guia, validar_guia

    if a.validar:
        errores = validar_guia(cargar_guia(a.guia))
        if errores:
            raise FotogramaError("La guia tiene errores:\n- " + "\n- ".join(errores))
        print("La guia es valida.")
        return 0
    formatos = [f.strip() for f in a.formatos.split(",") if f.strip()] if a.formatos else list(FORMATOS)
    avisos: list[str] = []
    hechos = construir_guia(a.guia, a.salida, formatos, avisos)
    for aviso in avisos:
        print(f"AVISO: {aviso}", file=sys.stderr)
    for f, ruta in hechos.items():
        print(f"{f}: {ruta}")
    return 0


def cmd_ejemplo(a) -> int:
    from fotograma.ejemplo import crear_ejemplo

    for f, ruta in crear_ejemplo(a.carpeta, narrar=a.narrar, preparar=not a.sin_preparar).items():
        print(f"{f}: {ruta}")
    return 0


def _args_tramo(p) -> None:
    p.add_argument("--minutos-tramo", type=float, default=5, help="minutos por tramo del indice (5)")


def _args_transcripcion(p) -> None:
    g = p.add_argument_group("transcripcion (faster-whisper, local)")
    g.add_argument("--modelo", default="large-v3-turbo",
                   help="modelo de whisper: tiny, base, small, medium, large-v3, large-v3-turbo (defecto)")
    g.add_argument("--idioma", default=None, help="codigo de idioma (es, en, pt...); sin esto lo detecta")
    g.add_argument("--vocabulario", default=None,
                   help="frase con nombres propios y jerga del video; mejora como se escriben")
    g.add_argument("--hilos", type=int, default=None, help="hilos de CPU (defecto: todos menos 2)")
    g.add_argument("--lote", type=int, default=4, help="lote de inferencia (4; 8 revienta la pila en Windows)")
    g.add_argument("--dispositivo", default="cpu", help="cpu (defecto) o cuda")


def _args_capturas(p) -> None:
    g = p.add_argument_group("capturas por cambio de pantalla (crv)")
    g.add_argument("--max-capturas", type=int, default=TOPE, help=f"tope de capturas ({TOPE})")
    g.add_argument("--ancho", type=int, default=1920, help="ancho de las capturas en px (1920)")
    g.add_argument("--desde", default=None, help="inicio de la ventana (90, 1:30, 00:01:30.5)")
    g.add_argument("--hasta", default=None, help="fin de la ventana")
    g.add_argument("--escena", type=float, default=None, help="sensibilidad 0-1 de crv; menos = mas capturas")


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fotograma", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"fotograma {__version__}")
    sub = p.add_subparsers(dest="comando", required=True, metavar="comando")

    s = sub.add_parser("doctor", help="comprueba la instalacion y dice que falta")
    s.set_defaults(func=cmd_doctor)

    s = sub.add_parser("preparar", help="transcripcion + capturas + indice de un video")
    s.add_argument("video")
    s.add_argument("salida", help="carpeta de trabajo del video")
    s.add_argument("--solo-transcripcion", action="store_true", help="no saca capturas (flujo recomendado)")
    s.add_argument("--solo-capturas", action="store_true", help="no transcribe")
    _args_transcripcion(s)
    _args_capturas(s)
    _args_tramo(s)
    s.set_defaults(func=cmd_preparar)

    s = sub.add_parser("transcribir", help="solo la transcripcion (y rehace el indice)")
    s.add_argument("video")
    s.add_argument("salida")
    _args_transcripcion(s)
    _args_tramo(s)
    s.set_defaults(func=cmd_transcribir)

    s = sub.add_parser("capturas", help="capturas por cambio de pantalla de todo el video o de una ventana")
    s.add_argument("video")
    s.add_argument("salida")
    _args_capturas(s)
    _args_tramo(s)
    s.set_defaults(func=cmd_capturas)

    s = sub.add_parser("capturar", help="cuadros exactos en los segundos indicados (ffmpeg)")
    s.add_argument("video")
    s.add_argument("salida")
    s.add_argument("--en", action="append", help="segundo del cuadro; se puede repetir")
    s.add_argument("--motivo", default=None, help="motivo para los --en (sale en el indice)")
    s.add_argument("--momentos", default=None, help="archivo YAML/JSON con la lista de momentos")
    s.add_argument("--tope", type=int, default=TOPE, help=f"maximo de cuadros por llamada ({TOPE})")
    _args_tramo(s)
    s.set_defaults(func=cmd_capturar)

    s = sub.add_parser("indice", help="rehace INDICE.md, tramos/ y hojas/ de una carpeta preparada")
    s.add_argument("salida")
    _args_tramo(s)
    s.set_defaults(func=cmd_indice)

    s = sub.add_parser("rejilla", help="dibuja una cuadricula con coordenadas sobre una captura")
    s.add_argument("imagen")
    s.add_argument("-o", "--salida", default=None, help="defecto: <imagen>.rejilla.png")
    s.add_argument("--paso", type=int, default=100, help="px entre lineas (100)")
    s.set_defaults(func=cmd_rejilla)

    s = sub.add_parser("anotar", help="vista previa de una captura anotada")
    s.add_argument("imagen")
    s.add_argument("anotaciones", help="YAML/JSON: lista de anotaciones o {recorte, anotaciones}")
    s.add_argument("-o", "--salida", default=None, help="defecto: <imagen>.anotada.png")
    s.add_argument("--ancho-max", type=int, default=None)
    s.set_defaults(func=cmd_anotar)

    s = sub.add_parser("guia", help="arma la guia (md, html, docx) desde guia.yaml")
    s.add_argument("guia")
    s.add_argument("-o", "--salida", default=None, help="carpeta de salida (defecto: 'salida' junto a la guia)")
    s.add_argument("--formatos", default=None, help="lista separada por comas: md,html,docx (defecto: todos)")
    s.add_argument("--validar", action="store_true", help="solo valida la guia, no genera nada")
    s.set_defaults(func=cmd_guia)

    s = sub.add_parser("ejemplo", help="genera el video sintetico de ejemplo y su guia")
    s.add_argument("carpeta")
    s.add_argument("--narrar", action="store_true", help="narra el video con la voz del sistema, si hay")
    s.add_argument("--sin-preparar", action="store_true", help="no transcribe ni corre crv sobre el ejemplo")
    s.set_defaults(func=cmd_ejemplo)
    return p


def _describir(e: Exception) -> str:
    if isinstance(e, UnidentifiedImageError):
        return f"el archivo no es una imagen valida o esta danado ({e})"
    if isinstance(e, UnicodeDecodeError):
        return f"un archivo de texto no esta en UTF-8: guardalo en UTF-8 ({e})"
    return str(e) or e.__class__.__name__


def main(argv: list[str] | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # la consola de Windows no siempre es UTF-8
        except (AttributeError, ValueError):
            pass
    a = construir_parser().parse_args(argv)
    if getattr(a, "solo_transcripcion", False) and getattr(a, "solo_capturas", False):
        print("error: --solo-transcripcion y --solo-capturas se excluyen", file=sys.stderr)
        return 2
    try:
        return a.func(a) or 0
    except FotogramaError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except (OSError, UnidentifiedImageError, UnicodeDecodeError) as e:
        print(f"error: {_describir(e)}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
