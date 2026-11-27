"""Dibujo de anotaciones sobre capturas, recorte, reduccion y rejilla de coordenadas.

Por que existe: la guia describe las anotaciones como datos (tipo, caja, color...) en
coordenadas de la captura ORIGINAL, y este modulo las pinta siempre sobre una copia, de modo
que la captura original no se toca y se puede re-renderizar con otro recorte o ancho. El orden
es fijo: anotar (coordenadas originales), recortar, reducir; asi las coordenadas escritas por
una persona o un modelo siguen valiendo sin importar el tamano final.

El grosor y el tamano de letra se expresan como si el lado MAYOR de la imagen midiera 1920 px y
se escalan con max(ancho, alto)/1920: asi una captura 4K y una de 1280 se ven con la misma
proporcion, y un video vertical de 720x1280 no deja las marcas diminutas (con ancho/1920 saldrian
a un tercio del tamano).
Las formas se dibujan en una capa RGBA y se componen sobre la imagen; la rejilla sirve para
que quien lea la captura (persona o modelo) obtenga coordenadas fiables.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from fotograma.util import FotogramaError

COLORES: dict[str, tuple[int, int, int]] = {
    "rojo": (229, 57, 53),
    "verde": (67, 160, 71),
    "azul": (30, 136, 229),
    "amarillo": (253, 216, 53),
    "naranja": (251, 140, 0),
    "morado": (142, 36, 170),
    "blanco": (255, 255, 255),
    "negro": (0, 0, 0),
}

ANCHO_BASE = 1920
GROSOR_DEFECTO = 6
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

# Campos obligatorios por tipo.
_OBLIGATORIOS: dict[str, tuple[str, ...]] = {
    "recuadro": ("caja",),
    "elipse": ("caja",),
    "flecha": ("desde", "hasta"),
    "linea": ("puntos",),
    "numero": ("en", "valor"),
    "marcador": ("en",),
    "texto": ("en", "texto"),
    "resaltado": ("caja",),
    "foco": ("caja",),
    "difuminar": ("caja",),
}
_NUMERICOS_OPCIONALES = ("grosor", "redondeo", "tamano", "bloque")


# ---------------------------------------------------------------- validacion

def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _color_valido(valor: object) -> bool:
    return isinstance(valor, str) and (valor.lower() in COLORES or bool(_HEX.match(valor)))


def _color(valor: object) -> tuple[int, int, int]:
    if not _color_valido(valor):
        raise FotogramaError(f"Color no valido: {valor!r}")
    texto = str(valor)
    if texto.lower() in COLORES:
        return COLORES[texto.lower()]
    return int(texto[1:3], 16), int(texto[3:5], 16), int(texto[5:7], 16)


def _es_punto(v: object) -> bool:
    return isinstance(v, (list, tuple)) and len(v) == 2 and all(_num(n) for n in v)


def _es_caja(v: object) -> bool:
    return (isinstance(v, (list, tuple)) and len(v) == 4 and all(_num(n) for n in v)
            and v[2] > 0 and v[3] > 0)


def _puntos_de(a: dict) -> list[tuple[float, float]]:
    """Puntos (x, y) que toca una anotacion ya validada, para revisar los limites."""
    pts: list[tuple[float, float]] = []
    if "caja" in a:
        x, y, w, h = a["caja"]
        pts += [(x, y), (x + w, y + h)]
    for campo in ("desde", "hasta", "en"):
        if campo in a:
            pts.append(tuple(a[campo]))
    pts += [tuple(p) for p in a.get("puntos", [])]
    return pts


def _escala(ancho: int, alto: int) -> float:
    """Factor de escala de grosores y tamanos: lado mayor / 1920."""
    return max(ancho, alto) / ANCHO_BASE


def _medida_texto(a: dict, k: float) -> tuple[float, float]:
    """Ancho y alto estimados del recuadro de un texto con su fuente y escala."""
    tam = max(1, round(a.get("tamano", 32) * k))
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    izq, arr, der, aba = d.multiline_textbbox((0, 0), str(a["texto"]), font=_fuente(tam))
    pad = max(2, round(tam * 0.3))
    return (der - izq) + 2 * pad, (aba - arr) + 2 * pad


def _rect_real(a: dict, k: float) -> tuple[float, float, float, float]:
    """Rectangulo (x0, y0, x1, y1) que ocupa de verdad una anotacion ya validada."""
    tipo = a["tipo"]
    if tipo == "texto":
        x, y = a["en"]
        w, h = _medida_texto(a, k)
        return x, y, x + w, y + h
    if tipo in ("numero", "marcador"):
        x, y = a["en"]
        base = 44 if tipo == "numero" else 40
        diam = max(4 if tipo == "numero" else 6, round(a.get("tamano", base) * k))
        r = diam / 2 + (diam * 0.08 if tipo == "marcador" else 0)
        return x - r, y - r, x + r, y + r
    pts = _puntos_de(a)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def validar_anotaciones(anotaciones: object, ancho: int | None = None,
                        alto: int | None = None, recorte: list | tuple | None = None) -> list[str]:
    """Errores legibles en espanol; lista vacia si todo esta bien.

    Si se dan ancho y alto, avisa tambien de coordenadas que caen fuera de la imagen y de textos,
    numeros y marcadores cuyo rectangulo real (estimado con la fuente y la escala max(ancho, alto)/1920)
    se sale de ella. Si se da `recorte` [x, y, w, h], avisa de cada anotacion que no se cruza con el
    recorte (suele ser que las coordenadas se leyeron sobre la imagen ya recortada). Las llamadas
    sin `recorte` siguen funcionando igual.
    """
    if anotaciones is None:
        return []
    if not isinstance(anotaciones, (list, tuple)):
        return ["las anotaciones deben ser una lista"]
    errores: list[str] = []
    k = _escala(ancho, alto) if ancho and alto else 1.0
    if recorte is not None and not _es_caja(recorte):
        errores.append("'recorte' debe ser [x, y, w, h] con numeros y w, h > 0")
        recorte = None
    for i, a in enumerate(anotaciones, start=1):
        if not isinstance(a, dict):
            errores.append(f"anotación {i}: debe ser un objeto con 'tipo'")
            continue
        tipo = a.get("tipo")
        if tipo is None:
            errores.append(f"anotación {i}: falta 'tipo'")
            continue
        if tipo not in _OBLIGATORIOS:
            errores.append(f"anotación {i}: tipo desconocido {tipo!r} "
                           f"(validos: {', '.join(_OBLIGATORIOS)})")
            continue
        pre = f"anotación {i} ({tipo})"
        n_antes = len(errores)
        for campo in _OBLIGATORIOS[tipo]:
            if campo not in a:
                errores.append(f"{pre}: falta '{campo}'")
        if "caja" in a and not _es_caja(a["caja"]):
            errores.append(f"{pre}: 'caja' debe ser [x, y, w, h] con numeros y w, h > 0")
        for campo in ("desde", "hasta", "en"):
            if campo in a and not _es_punto(a[campo]):
                errores.append(f"{pre}: '{campo}' debe ser [x, y] con numeros")
        if "puntos" in a:
            p = a["puntos"]
            if not (isinstance(p, (list, tuple)) and len(p) >= 2 and all(_es_punto(q) for q in p)):
                errores.append(f"{pre}: 'puntos' debe ser una lista de 2 o más [x, y]")
        if "valor" in a and (isinstance(a["valor"], (dict, list)) or a["valor"] is None
                             or str(a["valor"]).strip() == ""):
            errores.append(f"{pre}: 'valor' debe ser un número o un texto corto")
        if "texto" in a and (not isinstance(a["texto"], str) or not a["texto"].strip()):
            errores.append(f"{pre}: 'texto' debe ser un texto no vacío")
        for campo in ("color", "fondo"):
            if campo in a and not _color_valido(a[campo]):
                errores.append(f"{pre}: {campo} no válido {a[campo]!r} "
                               "(usa un nombre como 'rojo' o '#RRGGBB')")
        for campo in _NUMERICOS_OPCIONALES:
            if campo not in a:
                continue
            v = a[campo]
            if not (_num(v) and (v >= 0 if campo == "redondeo" else v > 0)):
                errores.append(f"{pre}: '{campo}' debe ser un número positivo")
        if "opacidad" in a and not (_num(a["opacidad"]) and 0 <= a["opacidad"] <= 1):
            errores.append(f"{pre}: 'opacidad' debe estar entre 0 y 1")
        if "discontinua" in a and not isinstance(a["discontinua"], bool):
            errores.append(f"{pre}: 'discontinua' debe ser verdadero o falso")
        if len(errores) != n_antes:
            continue
        if ancho and alto:
            fuera = False
            for x, y in _puntos_de(a):
                if x < 0 or y < 0 or x > ancho or y > alto:
                    errores.append(f"{pre}: la coordenada ({x:g}, {y:g}) cae fuera de la "
                                   f"imagen de {ancho}x{alto}")
                    fuera = True
                    break
            if not fuera and tipo in ("texto", "numero", "marcador"):
                x0, y0, x1, y1 = _rect_real(a, k)
                if x0 < -1 or y0 < -1 or x1 > ancho + 1 or y1 > alto + 1:
                    errores.append(f"{pre}: ocupa aprox. ({x0:.0f}, {y0:.0f})-({x1:.0f}, {y1:.0f}) y se "
                                   f"sale de la imagen de {ancho}x{alto}")
        if recorte is not None:
            x0, y0, x1, y1 = _rect_real(a, k)
            rx, ry, rw, rh = recorte
            if x1 <= rx or x0 >= rx + rw or y1 <= ry or y0 >= ry + rh:
                errores.append(f"{pre}: cae fuera del recorte {list(recorte)}: ¿coordenadas leídas "
                               "sobre la imagen ya recortada?")
    return errores


# ---------------------------------------------------------------- fuentes

_TIPOGRAFIAS = ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf", "segoeui.ttf",
                "Helvetica.ttc", "LiberationSans-Regular.ttf")


@lru_cache(maxsize=64)
def _fuente(tamano: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """TrueType comun (con tildes y ñ); si no hay ninguna, la fuente integrada de Pillow."""
    for nombre in _TIPOGRAFIAS:
        try:
            return ImageFont.truetype(nombre, tamano)
        except (OSError, ValueError):
            continue
    return ImageFont.load_default(size=tamano)


# ---------------------------------------------------------------- dibujo

def _con_alfa(rgb: tuple[int, int, int], alfa: float = 1.0) -> tuple[int, int, int, int]:
    return rgb[0], rgb[1], rgb[2], int(round(255 * alfa))


def _luminancia(rgb: tuple[int, int, int]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def _caja_xyxy(caja: list | tuple) -> tuple[float, float, float, float]:
    x, y, w, h = caja
    return x, y, x + w, y + h


def _trazo(d: ImageDraw.ImageDraw, puntos: list[tuple[float, float]], color: tuple, grosor: int,
           discontinua: bool = False) -> None:
    """Polilinea con uniones redondeadas; opcionalmente discontinua."""
    if discontinua:
        raya, hueco = 3.0 * grosor, 2.0 * grosor
        for (x0, y0), (x1, y1) in zip(puntos, puntos[1:]):
            largo = math.hypot(x1 - x0, y1 - y0)
            if largo == 0:
                continue
            ux, uy = (x1 - x0) / largo, (y1 - y0) / largo
            pos = 0.0
            while pos < largo:
                fin = min(pos + raya, largo)
                d.line([(x0 + ux * pos, y0 + uy * pos), (x0 + ux * fin, y0 + uy * fin)],
                       fill=color, width=grosor)
                pos += raya + hueco
        return
    d.line(puntos, fill=color, width=grosor, joint="curve")
    r = grosor / 2
    for x, y in (puntos[0], puntos[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=color)


def _flecha(d: ImageDraw.ImageDraw, desde: tuple, hasta: tuple, color: tuple, grosor: int) -> None:
    x0, y0 = desde
    x1, y1 = hasta
    largo = math.hypot(x1 - x0, y1 - y0)
    if largo == 0:
        return
    ux, uy = (x1 - x0) / largo, (y1 - y0) / largo
    cabeza = min(grosor * 4.0, largo)
    ancho = cabeza * 0.85
    bx, by = x1 - ux * cabeza, y1 - uy * cabeza  # base de la punta
    d.line([(x0, y0), (bx + ux, by + uy)], fill=color, width=grosor)
    px, py = -uy, ux
    d.polygon([(x1, y1), (bx + px * ancho / 2, by + py * ancho / 2),
               (bx - px * ancho / 2, by - py * ancho / 2)], fill=color)


def _texto(d: ImageDraw.ImageDraw, a: dict, color: tuple[int, int, int], k: float) -> None:
    tam = max(1, round(a.get("tamano", 32) * k))
    fuente = _fuente(tam)
    x, y = a["en"]
    fondo = _color(a["fondo"]) if "fondo" in a else color
    letra = (255, 255, 255) if _luminancia(fondo) < 170 else (0, 0, 0)
    texto = str(a["texto"])
    izq, arr, der, aba = d.multiline_textbbox((0, 0), texto, font=fuente)
    pad = max(2, round(tam * 0.3))
    d.rounded_rectangle([x, y, x + (der - izq) + 2 * pad, y + (aba - arr) + 2 * pad],
                        radius=max(1, round(tam * 0.2)), fill=_con_alfa(fondo, 0.95))
    d.multiline_text((x + pad - izq, y + pad - arr), texto, font=fuente, fill=letra + (255,))


def _dibujar_forma(base: Image.Image, a: dict, color: tuple[int, int, int], grosor: int,
                   k: float) -> None:
    """Pinta una anotacion de trazo sobre una capa RGBA y la compone en 'base' (RGBA)."""
    capa = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    tipo = a["tipo"]
    c = _con_alfa(color)
    if tipo == "recuadro":
        caja = _caja_xyxy(a["caja"])
        red = round(a.get("redondeo", 0) * k)
        if red > 0:
            d.rounded_rectangle(caja, radius=red, outline=c, width=grosor)
        else:
            d.rectangle(caja, outline=c, width=grosor)
    elif tipo == "elipse":
        d.ellipse(_caja_xyxy(a["caja"]), outline=c, width=grosor)
    elif tipo == "flecha":
        _flecha(d, tuple(a["desde"]), tuple(a["hasta"]), c, grosor)
    elif tipo == "linea":
        _trazo(d, [tuple(p) for p in a["puntos"]], c, grosor, bool(a.get("discontinua", False)))
    elif tipo == "numero":
        diam = max(4, round(a.get("tamano", 44) * k))
        x, y = a["en"]
        r = diam / 2
        borde = max(1, round(diam * 0.07))
        d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=(255, 255, 255, 255), width=borde)
        d.text((x, y), str(a["valor"]), font=_fuente(max(1, round(diam * 0.58))),
               fill=(255, 255, 255, 255), anchor="mm")
    elif tipo == "marcador":
        diam = max(6, round(a.get("tamano", 40) * k))
        x, y = a["en"]
        r = diam / 2
        fino = max(1, round(diam * 0.08))
        punto = diam * 0.14
        d.ellipse([x - r - fino, y - r - fino, x + r + fino, y + r + fino],
                  outline=(255, 255, 255, 255), width=fino)
        d.ellipse([x - r, y - r, x + r, y + r], outline=c, width=max(1, round(diam * 0.1)))
        d.ellipse([x - punto - fino, y - punto - fino, x + punto + fino, y + punto + fino],
                  fill=(255, 255, 255, 255))
        d.ellipse([x - punto, y - punto, x + punto, y + punto], fill=c)
    elif tipo == "texto":
        _texto(d, a, color, k)
    elif tipo == "resaltado":
        d.rectangle(_caja_xyxy(a["caja"]), fill=_con_alfa(color, 0.35))
    base.alpha_composite(capa)


def _foco(base: Image.Image, a: dict) -> None:
    opacidad = float(a.get("opacidad", 0.55))
    capa = Image.new("RGBA", base.size, (0, 0, 0, int(round(255 * opacidad))))
    x0, y0, x1, y1 = (round(v) for v in _caja_xyxy(a["caja"]))
    ImageDraw.Draw(capa).rectangle([x0, y0, x1 - 1, y1 - 1], fill=(0, 0, 0, 0))
    base.alpha_composite(capa)


def _difuminar(base: Image.Image, a: dict) -> None:
    x0, y0, x1, y1 = _caja_xyxy(a["caja"])
    x0, y0 = max(0, round(x0)), max(0, round(y0))
    x1, y1 = min(base.width, round(x1)), min(base.height, round(y1))
    if x1 <= x0 or y1 <= y0:
        return
    w, h = x1 - x0, y1 - y0
    bloque = max(1, round(a.get("bloque", max(8, w / 12))))
    zona = base.crop((x0, y0, x1, y1))
    chica = zona.resize((max(1, round(w / bloque)), max(1, round(h / bloque))), Image.BOX)
    base.paste(chica.resize((w, h), Image.NEAREST), (x0, y0))


def anotar(imagen: Image.Image, anotaciones: list[dict] | None,
           estilo: dict | None = None) -> Image.Image:
    """Copia RGB con las anotaciones dibujadas, en coordenadas de la imagen original."""
    estilo = estilo or {}
    errores = validar_anotaciones(anotaciones)
    if not _color_valido(estilo.get("color", "rojo")):
        errores.append(f"estilo: color no válido {estilo.get('color')!r}")
    if "grosor" in estilo and not (_num(estilo["grosor"]) and estilo["grosor"] > 0):
        errores.append("estilo: 'grosor' debe ser un número positivo")
    if errores:
        raise FotogramaError("; ".join(errores))
    base = imagen.convert("RGBA")
    k = _escala(base.width, base.height)
    color_def = _color(estilo.get("color", "rojo"))
    grosor_def = estilo.get("grosor", GROSOR_DEFECTO)
    lista = list(anotaciones or [])
    for a in lista:
        if a["tipo"] == "difuminar":
            _difuminar(base, a)
    for a in lista:
        if a["tipo"] == "foco":
            _foco(base, a)
    for a in lista:
        if a["tipo"] in ("difuminar", "foco"):
            continue
        color = _color(a["color"]) if "color" in a else (
            COLORES["amarillo"] if a["tipo"] == "resaltado" else color_def)
        grosor = max(1, round(a.get("grosor", grosor_def) * k))
        _dibujar_forma(base, a, color, grosor, k)
    return base.convert("RGB")


# ---------------------------------------------------------------- recorte y tamano

def recortar(imagen: Image.Image, recorte: list | tuple | None) -> Image.Image:
    """Recorta [x, y, w, h] acotado a los bordes; None devuelve la misma imagen."""
    if recorte is None:
        return imagen
    if not (isinstance(recorte, (list, tuple)) and len(recorte) == 4 and all(_num(n) for n in recorte)):
        raise FotogramaError("recorte debe ser [x, y, w, h] con numeros")
    x, y, w, h = recorte
    x0, y0 = max(0, round(x)), max(0, round(y))
    x1, y1 = min(imagen.width, round(x + w)), min(imagen.height, round(y + h))
    if x1 <= x0 or y1 <= y0:
        raise FotogramaError(f"El recorte {list(recorte)} no deja ningun pixel dentro de la imagen "
                             f"de {imagen.width}x{imagen.height}")
    return imagen.crop((x0, y0, x1, y1))


def reducir(imagen: Image.Image, ancho_max: int | None) -> Image.Image:
    """Si el ancho supera ancho_max, reduce con LANCZOS manteniendo la proporcion."""
    if not ancho_max or imagen.width <= ancho_max:
        return imagen
    alto = max(1, round(imagen.height * ancho_max / imagen.width))
    return imagen.resize((int(ancho_max), alto), Image.LANCZOS)


def renderizar(imagen: Image.Image, anotaciones: list[dict] | None = None,
               recorte: list | tuple | None = None, estilo: dict | None = None,
               ancho_max: int | None = None) -> Image.Image:
    """Anotar, luego recortar, luego reducir."""
    return reducir(recortar(anotar(imagen, anotaciones, estilo), recorte), ancho_max)


# ---------------------------------------------------------------- rejilla

def rejilla(imagen: Image.Image, paso: int = 100) -> Image.Image:
    """Copia con una cuadricula y rotulos de coordenadas (x arriba, y a la izquierda)."""
    if not _num(paso) or paso <= 0:
        raise FotogramaError("El paso de la rejilla debe ser un número positivo")
    paso = int(paso)
    base = imagen.convert("RGBA")
    k = _escala(base.width, base.height)
    capa = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    fino, grueso = max(1, round(1 * k)), max(1, round(2 * k))
    for n, x in enumerate(range(0, base.width, paso)):
        gordo = n % 5 == 0
        d.line([(x, 0), (x, base.height)], fill=(255, 0, 255, 150 if gordo else 85),
               width=grueso if gordo else fino)
    for n, y in enumerate(range(0, base.height, paso)):
        gordo = n % 5 == 0
        d.line([(0, y), (base.width, y)], fill=(0, 200, 255, 150 if gordo else 85),
               width=grueso if gordo else fino)
    fuente = _fuente(max(10, round(18 * k)))
    pad = max(1, round(2 * k))

    def rotulo(texto: str, x: int, y: int) -> None:
        izq, arr, der, aba = d.textbbox((0, 0), texto, font=fuente)
        d.rectangle([x, y, x + (der - izq) + 2 * pad, y + (aba - arr) + 2 * pad],
                    fill=(0, 0, 0, 200))
        d.text((x + pad - izq, y + pad - arr), texto, font=fuente, fill=(255, 255, 255, 255))

    for x in range(0, base.width, paso):
        rotulo(str(x), x + 1, 0)
    for y in range(paso, base.height, paso):
        rotulo(str(y), 0, y + 1)
    base.alpha_composite(capa)
    return base.convert("RGB")
