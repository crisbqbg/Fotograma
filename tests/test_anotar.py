"""Pruebas de anotar.py con imagenes generadas al vuelo (sin archivos binarios)."""
from __future__ import annotations

import pytest
from PIL import Image

from fotograma import anotar as A
from fotograma.util import FotogramaError

BLANCO = (255, 255, 255)


def lienzo(ancho=1920, alto=1080, color=BLANCO):
    return Image.new("RGB", (ancho, alto), color)


def igual(a, b, caja=None):
    if caja:
        a, b = a.crop(caja), b.crop(caja)
    return a.tobytes() == b.tobytes()


# ---- validacion

@pytest.mark.parametrize("anot, trozo", [
    ({"tipo": "flecha", "desde": [1, 1]}, "anotación 1 (flecha): falta 'hasta'"),
    ({"tipo": "pez"}, "tipo desconocido"),
    ({"caja": [1, 1, 2, 2]}, "falta 'tipo'"),
    ({"tipo": "recuadro", "caja": [1, 2, 3]}, "'caja'"),
    ({"tipo": "recuadro", "caja": [1, 2, 0, 5]}, "w, h > 0"),
    ({"tipo": "marcador", "en": [1]}, "'en'"),
    ({"tipo": "linea", "puntos": [[1, 1]]}, "'puntos'"),
    ({"tipo": "linea", "puntos": [[1, 1], [2]]}, "'puntos'"),
    ({"tipo": "recuadro", "caja": [1, 1, 5, 5], "color": "fucsia"}, "color no válido"),
    ({"tipo": "recuadro", "caja": [1, 1, 5, 5], "grosor": -2}, "'grosor'"),
    ({"tipo": "foco", "caja": [1, 1, 5, 5], "opacidad": 2}, "'opacidad'"),
    ({"tipo": "texto", "en": [1, 1]}, "falta 'texto'"),
    ({"tipo": "numero", "en": [1, 1]}, "falta 'valor'"),
    ("hola", "debe ser un objeto"),
])
def test_validacion_errores(anot, trozo):
    errores = A.validar_anotaciones([anot])
    assert errores and trozo in " ".join(errores)


def test_validacion_ok_y_numeracion():
    ok = {"tipo": "recuadro", "caja": [1, 1, 5, 5], "color": "#00FF00"}
    assert A.validar_anotaciones([ok]) == []
    assert A.validar_anotaciones(None) == []
    errores = A.validar_anotaciones([ok, ok, {"tipo": "flecha", "desde": [0, 0]}])
    assert errores[0].startswith("anotación 3 (flecha)")


def test_validacion_fuera_de_imagen():
    a = {"tipo": "recuadro", "caja": [350, 10, 100, 20]}
    assert A.validar_anotaciones([a]) == []
    errores = A.validar_anotaciones([a], 400, 300)
    assert errores and "fuera de la imagen" in errores[0]
    assert A.validar_anotaciones([{"tipo": "marcador", "en": [10, 10]}], 400, 300) == []


def test_anotar_invalida_lanza():
    with pytest.raises(FotogramaError, match="falta 'hasta'"):
        A.anotar(lienzo(), [{"tipo": "flecha", "desde": [0, 0]}])
    with pytest.raises(FotogramaError):
        A.anotar(lienzo(), [], {"color": "nada"})


# ---- dibujo

def test_copia_rgb_no_toca_original():
    img = lienzo().convert("RGBA")
    out = A.anotar(img, [{"tipo": "recuadro", "caja": [10, 10, 50, 50]}])
    assert out.mode == "RGB" and out is not img
    assert img.getpixel((10, 10)) == (255, 255, 255, 255)


def test_sin_anotaciones_igual():
    img = lienzo()
    assert igual(A.anotar(img, None), img)


def test_recuadro_borde_si_centro_no():
    out = A.anotar(lienzo(), [{"tipo": "recuadro", "caja": [100, 100, 100, 80]}])
    assert out.getpixel((100, 140)) != BLANCO
    assert out.getpixel((150, 140)) == BLANCO
    assert out.getpixel((20, 20)) == BLANCO


def test_recuadro_redondeo_y_elipse():
    out = A.anotar(lienzo(), [{"tipo": "recuadro", "caja": [100, 100, 100, 80], "redondeo": 30}])
    assert out.getpixel((100, 100)) == BLANCO  # la esquina queda redondeada
    out = A.anotar(lienzo(), [{"tipo": "elipse", "caja": [100, 100, 100, 80]}])
    assert out.getpixel((150, 100)) != BLANCO
    assert out.getpixel((150, 140)) == BLANCO
    assert out.getpixel((101, 101)) == BLANCO  # esquina de la caja fuera de la elipse


def test_flecha_punta_rellena():
    out = A.anotar(lienzo(), [{"tipo": "flecha", "desde": [50, 150], "hasta": [250, 150]}])
    assert out.getpixel((150, 150)) != BLANCO       # cuerpo
    assert out.getpixel((245, 150)) != BLANCO       # punta rellena
    assert out.getpixel((230, 142)) != BLANCO       # la punta es mas ancha que el cuerpo
    assert out.getpixel((150, 135)) == BLANCO
    assert out.getpixel((300, 150)) == BLANCO


def test_linea_y_discontinua():
    pts = [[20, 100], [380, 100]]
    solida = A.anotar(lienzo(), [{"tipo": "linea", "puntos": pts}])
    disc = A.anotar(lienzo(), [{"tipo": "linea", "puntos": pts, "discontinua": True}])

    def fila(im):
        return [im.getpixel((x, 100)) != BLANCO for x in range(30, 370)]

    assert all(fila(solida))
    assert any(fila(disc)) and not all(fila(disc))


def test_numero_y_marcador():
    out = A.anotar(lienzo(), [{"tipo": "numero", "en": [100, 100], "valor": 3, "color": "azul"}])
    assert out.getpixel((100 - 18, 100)) == A.COLORES["azul"]  # relleno del circulo
    assert out.getpixel((100 + 40, 100)) == BLANCO
    zona = [out.getpixel((x, y)) for x in range(90, 111) for y in range(90, 111)]
    assert BLANCO in zona and A.COLORES["azul"] in zona  # digito blanco sobre azul
    out = A.anotar(lienzo(), [{"tipo": "marcador", "en": [200, 150]}])
    assert out.getpixel((200, 150)) == A.COLORES["rojo"]
    assert out.getpixel((200 + 20, 150)) != BLANCO  # anillo
    assert out.getpixel((200 + 60, 150)) == BLANCO


def test_texto_multilinea_y_tildes():
    base = lienzo()
    out = A.anotar(base, [{"tipo": "texto", "en": [50, 50], "texto": "ñ y tildes: áéíóú\nsegunda línea",
                           "color": "negro"}])
    assert out.getpixel((55, 53))[0] < 40
    assert not igual(out, base)
    uno = A.anotar(base, [{"tipo": "texto", "en": [50, 50], "texto": "una"}])
    dos = A.anotar(base, [{"tipo": "texto", "en": [50, 50], "texto": "una\ndos"}])
    assert uno.getpixel((55, 100)) == BLANCO and dos.getpixel((55, 100)) != BLANCO
    out = A.anotar(base, [{"tipo": "texto", "en": [50, 50], "texto": "x", "fondo": "#00ff00"}])
    assert out.getpixel((55, 53))[1] > 200 and out.getpixel((55, 53))[0] < 40


def test_resaltado_tine_de_amarillo():
    out = A.anotar(lienzo(), [{"tipo": "resaltado", "caja": [100, 100, 100, 40]}])
    r, g, b = out.getpixel((150, 120))
    assert r > 200 and g > 200 and b < 200
    assert out.getpixel((150, 160)) == BLANCO
    gris = A.anotar(lienzo(color=(100, 100, 100)), [{"tipo": "resaltado", "caja": [0, 0, 50, 50]}])
    p = gris.getpixel((10, 10))
    assert p[2] < p[0] and p != (100, 100, 100)  # amarillento y aun translucido


def test_foco_oscurece_fuera():
    out = A.anotar(lienzo(), [{"tipo": "foco", "caja": [100, 100, 100, 80]}])
    assert out.getpixel((150, 140)) == BLANCO
    assert abs(out.getpixel((10, 10))[0] - 115) <= 1  # 255 * 0.45
    suave = A.anotar(lienzo(), [{"tipo": "foco", "caja": [100, 100, 100, 80], "opacidad": 0.2}])
    assert suave.getpixel((10, 10))[0] > out.getpixel((10, 10))[0]


def _dibujo_con_detalle():
    img = lienzo()
    for x in range(100, 200):
        for y in range(100, 180):
            img.putpixel((x, y), (x * 2 % 256, y * 3 % 256, (x + y) % 256))
    return img


def test_difuminar_solo_la_caja():
    img = _dibujo_con_detalle()
    caja = [100, 100, 100, 80]
    out = A.anotar(img, [{"tipo": "difuminar", "caja": caja, "bloque": 20}])
    assert not igual(out, img, (100, 100, 200, 180))
    assert igual(out, img, (0, 0, 100, 1080)) and igual(out, img, (200, 0, 1920, 1080))
    assert igual(out, img, (0, 0, 1920, 100)) and igual(out, img, (0, 180, 1920, 1080))
    assert out.getpixel((101, 101)) == out.getpixel((110, 110))  # bloque uniforme
    assert A.anotar(img, [{"tipo": "difuminar", "caja": caja}]).size == img.size  # bloque por defecto


def test_orden_difuminar_primero():
    img = _dibujo_con_detalle()
    dif = {"tipo": "difuminar", "caja": [100, 100, 100, 80], "bloque": 20}
    rec = {"tipo": "recuadro", "caja": [110, 110, 80, 60], "color": "negro", "grosor": 4}
    a = A.anotar(img, [rec, dif])
    b = A.anotar(img, [dif, rec])
    assert igual(a, b)
    assert a.getpixel((111, 130)) == A.COLORES["negro"]  # el recuadro sigue nitido sobre lo pixelado


def test_orden_de_la_lista_para_el_resto():
    img = lienzo()
    r1 = {"tipo": "recuadro", "caja": [50, 50, 100, 100], "color": "rojo", "grosor": 10}
    r2 = {"tipo": "recuadro", "caja": [50, 50, 100, 100], "color": "azul", "grosor": 10}
    assert A.anotar(img, [r1, r2]).getpixel((52, 100)) == A.COLORES["azul"]
    assert A.anotar(img, [r2, r1]).getpixel((52, 100)) == A.COLORES["rojo"]


def test_colores_nombre_y_hex():
    for nombre, rgb in A.COLORES.items():
        assert A._color(nombre) == rgb
    assert A._color("#0a0B0c") == (10, 11, 12)
    out = A.anotar(lienzo(), [{"tipo": "recuadro", "caja": [50, 50, 100, 100], "color": "#123456",
                               "grosor": 8}])
    assert out.getpixel((52, 100)) == (0x12, 0x34, 0x56)
    out = A.anotar(lienzo(), [{"tipo": "recuadro", "caja": [50, 50, 100, 100]}], {"color": "verde"})
    assert out.getpixel((52, 100)) == A.COLORES["verde"]


def _grosor_vertical(img, x):
    return sum(1 for y in range(img.height) if img.getpixel((x, y)) != BLANCO)


def test_escalado_de_grosor_con_el_ancho():
    anot = [{"tipo": "linea", "puntos": [[100, 300], [900, 300]], "grosor": 20}]
    chica = A.anotar(lienzo(960, 600), anot)    # k = 0.5 (lado mayor 960)
    grande = A.anotar(lienzo(1920, 600), anot)  # k = 1
    doble = A.anotar(lienzo(3840, 600), anot)   # k = 2
    assert [_grosor_vertical(i, 300) for i in (chica, grande, doble)] == [10, 20, 40]
    diminuta = A.anotar(lienzo(100, 100), [{"tipo": "linea", "puntos": [[5, 50], [90, 50]], "grosor": 1}])
    assert _grosor_vertical(diminuta, 50) >= 1  # minimo 1 px


# ---- recorte, reduccion, renderizar

def test_recortar_acotado():
    img = lienzo(400, 300)
    assert A.recortar(img, None) is img
    assert A.recortar(img, [10, 20, 100, 50]).size == (100, 50)
    assert A.recortar(img, [-50, -50, 100, 100]).size == (50, 50)
    assert A.recortar(img, [350, 250, 500, 500]).size == (50, 50)
    with pytest.raises(FotogramaError):
        A.recortar(img, [500, 500, 10, 10])
    with pytest.raises(FotogramaError):
        A.recortar(img, [1, 2, 3])


def test_reducir():
    img = lienzo(400, 200)
    assert A.reducir(img, 200).size == (200, 100)
    assert A.reducir(img, 400) is img
    assert A.reducir(img, 1000) is img
    assert A.reducir(img, None) is img


def test_renderizar_orden():
    img = lienzo()
    out = A.renderizar(img, [{"tipo": "recuadro", "caja": [100, 100, 100, 100], "color": "negro",
                              "grosor": 10}], recorte=[90, 90, 200, 200], ancho_max=100)
    assert out.size == (100, 100)
    # el borde izquierdo (x 100..110 en el original) cae en 10..20 del recorte y 5..10 reducido
    assert out.getpixel((7, 50))[0] < 120
    assert A.renderizar(img).size == img.size


# ---- rejilla

def test_rejilla():
    img = lienzo(600, 400)
    out = A.rejilla(img, 100)
    assert out.mode == "RGB" and out.size == img.size and not igual(out, img)
    assert out.getpixel((100, 200)) != BLANCO       # linea vertical
    assert out.getpixel((250, 150)) == BLANCO       # entre lineas
    assert min(out.getpixel((102, 2))) < 60         # rotulo con fondo oscuro arriba
    assert min(out.getpixel((2, 102))) < 60         # y a la izquierda
    assert igual(img, lienzo(600, 400))             # la original no cambia
    with pytest.raises(FotogramaError):
        A.rejilla(img, 0)


def test_rejilla_gruesa_cada_cinco():
    out = A.rejilla(lienzo(1920, 600), 100)

    def ancho(x):
        return sum(1 for dx in range(-4, 5) if out.getpixel((x + dx, 350)) != BLANCO)

    assert ancho(500) > ancho(100)


# ---- regresiones de la revision

@pytest.mark.parametrize("campo", ["redondeo", "tamano", "opacidad", "bloque", "grosor"])
def test_numericos_opcionales_como_texto_son_error_y_no_traza(campo):
    tipo = {"redondeo": "recuadro", "tamano": "numero", "opacidad": "foco", "bloque": "difuminar",
            "grosor": "recuadro"}[campo]
    a = {"tipo": tipo, "caja": [1, 1, 5, 5], "en": [5, 5], "valor": 1, campo: "10"}
    errores = A.validar_anotaciones([a])
    assert any(campo in e for e in errores)


def test_valor_numero_no_valido_es_error():
    assert A.validar_anotaciones([{"tipo": "numero", "en": [5, 5], "valor": None}])
    assert A.validar_anotaciones([{"tipo": "numero", "en": [5, 5], "valor": [1]}])


def test_escala_usa_el_lado_mayor_en_video_vertical():
    # 720x1280: k = 1280/1920 = 2/3; antes salia 720/1920 = 0.375 y la linea quedaba finisima.
    anot = [{"tipo": "linea", "puntos": [[100, 300], [600, 300]], "grosor": 30}]
    out = A.anotar(lienzo(720, 1280), anot)
    assert _grosor_vertical(out, 300) == 20
    assert A._escala(720, 1280) == pytest.approx(1280 / 1920)


def test_texto_que_se_sale_de_la_imagen_avisa():
    ok = {"tipo": "texto", "en": [10, 10], "texto": "Hola"}
    assert A.validar_anotaciones([ok], 1920, 1080) == []
    # El ancla (1800, 20) esta dentro, pero el rectangulo del texto no.
    largo = {"tipo": "texto", "en": [1800, 20], "texto": "Un texto bastante largo", "tamano": 40}
    avisos = A.validar_anotaciones([largo], 1920, 1080)
    assert len(avisos) == 1 and "se sale de la imagen" in avisos[0]
    num = {"tipo": "numero", "en": [5, 5], "valor": 1}
    assert "se sale de la imagen" in A.validar_anotaciones([num], 1920, 1080)[0]
    marc = {"tipo": "marcador", "en": [1915, 500]}
    assert "se sale de la imagen" in A.validar_anotaciones([marc], 1920, 1080)[0]


def test_aviso_de_recorte():
    dentro = {"tipo": "recuadro", "caja": [120, 120, 50, 50]}
    cruza = {"tipo": "recuadro", "caja": [50, 50, 100, 100]}
    fuera = {"tipo": "flecha", "desde": [10, 10], "hasta": [60, 40]}
    avisos = A.validar_anotaciones([dentro, cruza, fuera], 1920, 1080, recorte=[100, 100, 400, 300])
    assert len(avisos) == 1
    assert "anotación 3" in avisos[0] and "fuera del recorte" in avisos[0]
    assert "ya recortada" in avisos[0]
    assert A.validar_anotaciones([dentro, cruza, fuera], 1920, 1080) == []  # sin recorte: igual que antes
    assert A.validar_anotaciones([dentro], recorte=[0, 0, 0, 5])  # recorte mal formado
