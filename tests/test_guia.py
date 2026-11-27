"""Pruebas de guia.py: carga, validacion y construccion (con imagenes; un caso con video)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from PIL import Image

from fotograma import guia as g
from fotograma.util import FotogramaError, buscar_programa

from _ayuda_video import hacer_video


def _png(ruta: Path, ancho: int = 400, alto: int = 200, color=(200, 200, 200)) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (ancho, alto), color).save(ruta)
    return ruta


def _escribir(ruta: Path, datos: dict) -> Path:
    ruta.write_text(yaml.safe_dump(datos, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return ruta


def _errores(tmp_path: Path, datos: dict) -> list[str]:
    ruta = _escribir(tmp_path / "guia.yaml", datos)
    return g.validar_guia(g.cargar_guia(ruta))


def _hay(errores: list[str], texto: str) -> bool:
    return any(texto in e for e in errores)


@pytest.fixture
def base(tmp_path):
    _png(tmp_path / "a.png")
    _png(tmp_path / "b.png", 300, 150)
    return tmp_path


def _valida(**extra) -> dict:
    d = {"titulo": "Guia", "pasos": [{"titulo": "Uno", "imagen": "a.png"}]}
    d.update(extra)
    return d


# ---------------------------------------------------------------- carga

def test_atajo_se_normaliza_a_capturas(base):
    ruta = _escribir(base / "guia.yaml", {"titulo": "T", "pasos": [
        {"titulo": "P", "imagen": "a.png", "recorte": [0, 0, 10, 10], "pie": "pie",
         "anotaciones": [{"tipo": "marcador", "en": [5, 5]}]},
        {"titulo": "Solo texto"},
    ]})
    guia = g.cargar_guia(ruta)
    p1, p2 = guia["pasos"]
    assert p1["capturas"] == [{"imagen": "a.png", "recorte": [0, 0, 10, 10], "pie": "pie",
                               "anotaciones": [{"tipo": "marcador", "en": [5, 5]}]}]
    for k in ("imagen", "recorte", "pie", "anotaciones"):
        assert k not in p1
    assert p2["capturas"] == []


def test_secciones_no_se_numeran_y_pasos_si(base):
    _escribir(base / "guia.yaml", {"titulo": "T", "pasos": [
        {"seccion": "A"}, {"titulo": "uno", "imagen": "a.png"},
        {"seccion": "B"}, {"titulo": "dos", "imagen": "a.png"},
        {"seccion": "C"}, {"titulo": "tres", "imagen": "b.png"},
    ]})
    doc = g.resolver(g.cargar_guia(base / "guia.yaml"), base / "out")
    pasos = [b for b in doc["bloques"] if b["tipo"] == "paso"]
    secciones = [b for b in doc["bloques"] if b["tipo"] == "seccion"]
    assert [p["numero"] for p in pasos] == [1, 2, 3]
    assert all("numero" not in s for s in secciones)
    assert [s["titulo"] for s in secciones] == ["A", "B", "C"]


def test_cargar_guia_formas_invalidas(tmp_path):
    ruta = tmp_path / "g.yaml"
    ruta.write_text("- 1\n- 2\n", encoding="utf-8")
    with pytest.raises(FotogramaError):
        g.cargar_guia(ruta)
    ruta.write_text("titulo: x\npasos: 3\n", encoding="utf-8")
    with pytest.raises(FotogramaError, match="pasos"):
        g.cargar_guia(ruta)


# ---------------------------------------------------------------- validacion

def test_guia_valida_sin_errores(base):
    assert _errores(base, _valida()) == []


def test_falta_titulo(base):
    d = _valida()
    del d["titulo"]
    assert _hay(_errores(base, d), "Falta 'titulo'")


def test_claves_desconocidas_en_guia(base):
    assert _hay(_errores(base, _valida(autro="x")), "Claves desconocidas en la guia")


def test_claves_desconocidas_en_estilo(base):
    assert _hay(_errores(base, _valida(estilo={"colr": "rojo"})), "'estilo'")


def test_clave_desconocida_en_paso_anotacion_mal_escrita(base):
    d = _valida()
    d["pasos"][0]["anotacion"] = [{"tipo": "marcador", "en": [1, 1]}]
    assert _hay(_errores(base, d), "anotacion")


def test_clave_desconocida_en_captura(base):
    d = _valida()
    d["pasos"] = [{"titulo": "x", "capturas": [{"imagen": "a.png", "anotacion": []}]}]
    errores = _errores(base, d)
    assert _hay(errores, "captura 1") and _hay(errores, "claves desconocidas")


def test_tiempo_e_imagen_a_la_vez(base):
    d = _valida(video="v.mp4")
    d["pasos"] = [{"titulo": "x", "capturas": [{"tiempo": 1, "imagen": "a.png"}]}]
    assert _hay(_errores(base, d), "exactamente uno")


def test_captura_sin_tiempo_ni_imagen(base):
    d = _valida()
    d["pasos"] = [{"titulo": "x", "capturas": [{"pie": "nada"}]}]
    assert _hay(_errores(base, d), "exactamente uno")


def test_atajo_con_recorte_pero_sin_origen(base):
    d = _valida()
    d["pasos"] = [{"titulo": "x", "recorte": [0, 0, 10, 10]}]
    assert _hay(_errores(base, d), "ni 'tiempo' ni 'imagen'")


def test_atajo_y_capturas_a_la_vez(base):
    d = _valida()
    d["pasos"] = [{"titulo": "x", "imagen": "a.png", "capturas": [{"imagen": "b.png"}]}]
    assert _hay(_errores(base, d), "no los dos")


def test_tiempo_sin_video(base):
    d = _valida()
    d["pasos"] = [{"titulo": "x", "tiempo": 2}]
    assert _hay(_errores(base, d), "no tiene 'video'")


def test_video_inexistente(base):
    assert _hay(_errores(base, _valida(video="no_esta.mp4")), "No existe el video")


def test_tiempo_mal_escrito(base):
    d = _valida(video="v.mp4")
    d["pasos"] = [{"titulo": "x", "tiempo": "abc"}]
    assert _hay(_errores(base, d), "Tiempo no valido")


def test_imagen_inexistente(base):
    d = _valida()
    d["pasos"][0]["imagen"] = "fantasma.png"
    assert _hay(_errores(base, d), "no existe la imagen")


@pytest.mark.parametrize("recorte", [[0, 0, 10], [0, 0, 0, 10], [0, 0, "a", 10], "0,0,10,10", [0, 0, 10, -5]])
def test_recorte_mal_formado(base, recorte):
    d = _valida()
    d["pasos"][0]["recorte"] = recorte
    assert _hay(_errores(base, d), "'recorte'")


def test_anotacion_invalida(base):
    d = _valida()
    d["pasos"][0]["anotaciones"] = [{"tipo": "recuadro"}, {"tipo": "dragon", "en": [1, 1]}]
    errores = _errores(base, d)
    assert _hay(errores, "falta 'caja'") and _hay(errores, "tipo desconocido")


def test_anotaciones_no_es_lista(base):
    d = _valida()
    d["pasos"][0]["anotaciones"] = {"tipo": "marcador"}
    assert _hay(_errores(base, d), "'anotaciones' debe ser una lista")


def test_seccion_con_claves_de_mas(base):
    d = _valida()
    d["pasos"].insert(0, {"seccion": "S", "titulo": "sobra"})
    assert _hay(_errores(base, d), "una seccion solo lleva 'seccion'")


def test_seccion_vacia(base):
    d = _valida()
    d["pasos"].insert(0, {"seccion": ""})
    assert _hay(_errores(base, d), "'seccion' vacia")


def test_guia_sin_pasos(base):
    assert _hay(_errores(base, {"titulo": "T", "pasos": []}), "ningun paso")
    assert _hay(_errores(base, {"titulo": "T", "pasos": [{"seccion": "solo"}]}), "ningun paso")


def test_paso_sin_titulo(base):
    d = _valida()
    del d["pasos"][0]["titulo"]
    assert _hay(_errores(base, d), "falta 'titulo'")


def test_estilo_grosor_negativo(base):
    assert _hay(_errores(base, _valida(estilo={"grosor": -3})), "'grosor'")


def test_estilo_color_invalido(base):
    assert _hay(_errores(base, _valida(estilo={"color": "fucsia"})), "estilo")


def test_se_acumulan_varios_errores(base):
    d = {"pasos": [{"imagen": "x.png"}], "raro": 1}
    assert len(g.validar_guia(g.cargar_guia(_escribir(base / "guia.yaml", d)))) >= 3


# ---------------------------------------------------------------- construccion con imagenes

def _guia_imagenes(base: Path, **extra) -> Path:
    _png(base / "grande.png", 800, 400)
    datos = {
        "titulo": "Guia de prueba",
        "estilo": {"ancho_max": 300},
        "pasos": [
            {"seccion": "Inicio"},
            {"titulo": "Uno", "imagen": "grande.png", "recorte": [0, 0, 600, 300],
             "anotaciones": [{"tipo": "recuadro", "caja": [10, 10, 100, 50]}]},
            {"titulo": "Dos", "capturas": [{"imagen": "a.png", "pie": "A"},
                                           {"imagen": "b.png", "pie": "B"}]},
        ],
    }
    datos.update(extra)
    return _escribir(base / "guia.yaml", datos)


def test_construir_recorta_y_reduce(base):
    ruta = _guia_imagenes(base)
    hechos = g.construir_guia(ruta)
    assert set(hechos) == {"md", "html", "docx"}
    assert all(p.is_file() for p in hechos.values())
    caps = base / "salida" / "capturas"
    assert sorted(p.name for p in caps.iterdir()) == ["paso-01-1.png", "paso-02-1.png", "paso-02-2.png"]
    with Image.open(caps / "paso-01-1.png") as im:
        assert im.size == (300, 150)  # recorte 600x300, reducido a ancho_max 300
    with Image.open(caps / "paso-02-1.png") as im:
        assert im.size == (300, 150)  # 400x200 original, reducido a 300
    with Image.open(caps / "paso-02-2.png") as im:
        assert im.size == (300, 150)  # 300x150: ni se agranda ni se reduce


def test_construir_ancho_max_por_defecto_no_agranda(base):
    ruta = _escribir(base / "guia.yaml", _valida())
    g.construir_guia(ruta, formatos=["md"])
    with Image.open(base / "salida" / "capturas" / "paso-01-1.png") as im:
        assert im.size == (400, 200)


@pytest.mark.parametrize("formato", ["md", "html", "docx"])
def test_construir_un_solo_formato(base, formato):
    ruta = _guia_imagenes(base)
    hechos = g.construir_guia(ruta, base / "o", formatos=(formato,))
    assert list(hechos) == [formato]
    assert hechos[formato].is_file()


def test_construir_los_tres_formatos_en_salida_indicada(base):
    hechos = g.construir_guia(_guia_imagenes(base), base / "otra")
    assert {p.name for p in hechos.values()} == {"guia.md", "guia.html", "guia.docx"}
    assert all(p.parent == base / "otra" for p in hechos.values())


def test_avisos_de_coordenadas_fuera_de_la_imagen(base):
    ruta = _escribir(base / "guia.yaml", _valida())
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    datos["pasos"][0]["anotaciones"] = [{"tipo": "marcador", "en": [5000, 10]}]
    _escribir(ruta, datos)
    avisos: list[str] = []
    g.construir_guia(ruta, formatos=["md"], avisos=avisos)
    assert len(avisos) == 1
    assert "Paso 1, captura 1" in avisos[0] and "fuera" in avisos[0]


def test_sin_avisos_si_todo_cabe(base):
    avisos: list[str] = []
    g.construir_guia(_guia_imagenes(base), formatos=["md"], avisos=avisos)
    assert avisos == []


def test_formato_desconocido(base):
    with pytest.raises(FotogramaError, match="Formatos desconocidos"):
        g.construir_guia(_guia_imagenes(base), formatos=["md", "pdf"])
    assert not (base / "salida").exists()


def test_error_de_validacion_no_deja_salida_a_medias(base):
    ruta = _guia_imagenes(base)
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    datos["pasos"][1]["anotacion"] = []  # mal escrito
    _escribir(ruta, datos)
    with pytest.raises(FotogramaError, match="La guia tiene errores"):
        g.construir_guia(ruta)
    assert not (base / "salida").exists()


def test_error_de_validacion_respeta_salida_existente(base):
    ruta = _guia_imagenes(base)
    g.construir_guia(ruta)
    antes = sorted(p.name for p in (base / "salida" / "capturas").iterdir())
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    datos["pasos"][2]["capturas"][0]["imagen"] = "fantasma.png"
    _escribir(ruta, datos)
    with pytest.raises(FotogramaError):
        g.construir_guia(ruta)
    assert sorted(p.name for p in (base / "salida" / "capturas").iterdir()) == antes


def test_guia_json(base):
    ruta = base / "guia.json"
    ruta.write_text(json.dumps(_valida()), encoding="utf-8")
    assert g.construir_guia(ruta, formatos=["md"])["md"].is_file()


# ---------------------------------------------------------------- con video

@pytest.mark.lento
def test_construir_con_tiempo_usa_cache_de_cuadros(tmp_path):
    if buscar_programa("ffmpeg") is None:
        pytest.skip("falta ffmpeg")
    hacer_video(tmp_path / "demo.mp4")
    ruta = _escribir(tmp_path / "guia.yaml", {
        "titulo": "Con video", "video": "demo.mp4",
        "pasos": [
            {"titulo": "A", "tiempo": 1.5, "recorte": [0, 0, 160, 120],
             "anotaciones": [{"tipo": "recuadro", "caja": [10, 10, 50, 30]}]},
            {"titulo": "B", "capturas": [{"tiempo": "0:02", "pie": "x"}, {"tiempo": 1.5}]},
        ],
    })
    g.construir_guia(ruta, formatos=["md"])
    cache = tmp_path / "salida" / ".cuadros"
    cuadros = sorted(cache.rglob("*.png"))
    assert len(cuadros) == 2  # 1.5 s y 2 s; el 1.5 repetido se reutiliza
    marcas = {p.name: p.stat().st_mtime_ns for p in cuadros}
    with Image.open(tmp_path / "salida" / "capturas" / "paso-01-1.png") as im:
        assert im.size == (160, 120)

    g.construir_guia(ruta, formatos=["md"])
    assert {p.name: p.stat().st_mtime_ns for p in cache.rglob("*.png")} == marcas  # no se rehicieron
