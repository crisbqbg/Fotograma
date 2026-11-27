import json

import pytest
from PIL import Image

from fotograma.indice import generar_indice
from fotograma.util import FotogramaError


def _jpg(ruta, color=(200, 50, 50)):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 36), color).save(ruta)


def _crv(salida, tiempos, carpeta="crv", motivos=None):
    """Escribe frames.json (en el orden dado) e imagenes pequenas."""
    frames = []
    for i, t in enumerate(tiempos):
        nombre = f"frame_{i + 1:03d}.jpg"
        _jpg(salida / carpeta / "frames" / nombre)
        frames.append({"file": nombre, "timestamp_sec": t, "selection_reason": (motivos or {}).get(i, "scene")})
    (salida / carpeta / "frames.json").write_text(json.dumps({"frames": frames}), encoding="utf-8")


def _trans(salida, palabras, duracion, modelo="modelo-x"):
    """palabras: lista de (inicio, texto, prob). Un solo segmento."""
    seg = {"inicio": palabras[0][0] if palabras else 0, "fin": duracion, "texto": " ".join(p[1] for p in palabras),
           "palabras": [{"inicio": i, "fin": i + 0.2, "palabra": w, "prob": p} for i, w, p in palabras]}
    datos = {"video": "demo.mp4", "modelo": modelo, "idioma": "es", "duracion": duracion,
             "segundos_proceso": 1.0, "segmentos": [seg]}
    (salida / "transcripcion.json").write_text(json.dumps(datos), encoding="utf-8")


def _filas(texto):
    return [l for l in texto.splitlines() if l.startswith("| ") and not l.startswith("| #") and "---" not in l]


def test_reparto_por_palabra_corchetes_y_hueco(tmp_path):
    _crv(tmp_path, [0, 10, 40])
    _trans(tmp_path, [(0.5, "hola", 0.9), (1.0, "mundo", 0.2), (12.0, "dos|tres", 0.9), (41.0, "fin", 0.9)], 60)
    r = generar_indice(tmp_path)
    assert r == {"capturas": 3, "tramos": 1, "hojas": 1}
    tramo = (tmp_path / "tramos" / "tramo_01.md").read_text(encoding="utf-8")
    f = _filas(tramo)
    assert len(f) == 3
    assert "hola [mundo]" in f[0] and "dos/tres" not in f[0]
    assert "dos/tres" in f[1] and "HUECO" not in f[0]
    assert "fin" in f[2]
    # captura 2: 10 -> 40 son 30 s > 15
    assert "**HUECO 30 s**" in f[1]
    # captura 3: 40 -> 60 son 20 s
    assert "**HUECO 20 s**" in f[2]
    assert "(../crv/frames/frame_001.jpg)" in f[0]
    assert "(../hojas/hoja_001.jpg)" in f[0]
    assert (tmp_path / "hojas" / "hoja_001.jpg").is_file()


def test_indice_md(tmp_path):
    _crv(tmp_path, [0, 5])
    _trans(tmp_path, [(0.5, "hola", 0.9)], 20, modelo="m-test")
    generar_indice(tmp_path)
    md = (tmp_path / "INDICE.md").read_text(encoding="utf-8")
    assert md.startswith("# Indice: demo.mp4")
    assert "m-test" in md and "HUECO" in md and "subagente" in md
    assert "Tramo | Desde | Hasta | Capturas | Palabras | Empieza con..." in md
    assert "[tramos/tramo_01.md](tramos/tramo_01.md)" in md
    assert "\\" not in md


def test_1005_capturas_orden_por_tiempo(tmp_path):
    n = 1005
    # frame_001..frame_1005 con tiempo creciente; frames.json en orden de NOMBRE (como crv)
    nombres = sorted(f"frame_{i:03d}.jpg" for i in range(1, n + 1))
    img = tmp_path / "crv" / "frames"
    _jpg(img / "base.jpg")
    frames = []
    for nom in nombres:
        i = int(nom[6:-4])
        (img / nom).write_bytes((img / "base.jpg").read_bytes())
        frames.append({"file": nom, "timestamp_sec": float(i), "selection_reason": "scene"})
    assert [f["file"] for f in frames][100:103] != ["frame_101.jpg", "frame_102.jpg", "frame_103.jpg"]
    (tmp_path / "crv" / "frames.json").write_text(json.dumps({"frames": frames}), encoding="utf-8")
    r = generar_indice(tmp_path, minutos_tramo=5, por_hoja=12)
    assert r["capturas"] == 1005
    assert r["hojas"] == 84
    assert r["tramos"] == 4  # ultima captura en 1005 s -> 4 tramos de 300 s
    f = _filas((tmp_path / "tramos" / "tramo_01.md").read_text(encoding="utf-8"))
    # la fila k lleva el #k y el frame_k: el orden es el del tiempo
    assert f[99].startswith("| 100 |") and "frame_100.jpg" in f[99]
    assert f[100].startswith("| 101 |") and "frame_101.jpg" in f[100]
    tiempos = [int(l.split("|")[2].strip()[3:5]) * 60 + int(l.split("|")[2].strip()[6:8]) for l in f]
    assert tiempos == sorted(tiempos)


def test_tramos_y_numeracion_global(tmp_path):
    _crv(tmp_path, [0, 100, 200, 310, 400, 700])
    _trans(tmp_path, [(5, "uno", 1), (320, "dos", 1), (650, "tres", 1)], 700)
    r = generar_indice(tmp_path, minutos_tramo=5)
    assert r["tramos"] == 3
    t2 = (tmp_path / "tramos" / "tramo_02.md").read_text(encoding="utf-8")
    f = _filas(t2)
    assert [l.split("|")[1].strip() for l in f] == ["4", "5"]
    t3 = (tmp_path / "tramos" / "tramo_03.md").read_text(encoding="utf-8")
    assert [l.split("|")[1].strip() for l in _filas(t3)] == ["6"]
    md = (tmp_path / "INDICE.md").read_text(encoding="utf-8")
    assert "| 1 | 00:00:00 | 00:05:00 | 3 | 1 | uno |" in md


def test_regenerar_borra_tramos_y_hojas_viejos(tmp_path):
    _crv(tmp_path, [0, 400])
    _trans(tmp_path, [(1, "a", 1)], 500)
    generar_indice(tmp_path, minutos_tramo=5, por_hoja=1)
    assert (tmp_path / "tramos" / "tramo_02.md").exists() and (tmp_path / "hojas" / "hoja_002.jpg").exists()
    generar_indice(tmp_path, minutos_tramo=60, por_hoja=12)
    assert not (tmp_path / "tramos" / "tramo_02.md").exists()
    assert not (tmp_path / "hojas" / "hoja_002.jpg").exists()


def test_solo_transcripcion(tmp_path):
    seg = [{"inicio": 3.0, "fin": 5.0, "texto": "buenos dias a todos", "palabras": []},
           {"inicio": 400.0, "fin": 402.0, "texto": "segundo tramo", "palabras": []}]
    (tmp_path / "transcripcion.json").write_text(json.dumps(
        {"video": "d.mp4", "modelo": "m", "duracion": 500, "segmentos": seg}), encoding="utf-8")
    r = generar_indice(tmp_path)
    assert r == {"capturas": 0, "tramos": 2, "hojas": 0}
    t1 = (tmp_path / "tramos" / "tramo_01.md").read_text(encoding="utf-8")
    assert "[00:00:03] buenos dias a todos" in t1
    assert "| # |" not in t1
    assert not (tmp_path / "hojas").exists() or not list((tmp_path / "hojas").glob("*.jpg"))
    assert "buenos dias a todos" in (tmp_path / "INDICE.md").read_text(encoding="utf-8")


def test_solo_capturas(tmp_path):
    _crv(tmp_path, [0, 30, 90])
    r = generar_indice(tmp_path)
    assert r["capturas"] == 3 and r["tramos"] == 1
    t = (tmp_path / "tramos" / "tramo_01.md").read_text(encoding="utf-8")
    assert len(_filas(t)) == 3
    assert "ninguna" in (tmp_path / "INDICE.md").read_text(encoding="utf-8")


def test_varias_carpetas_crv_y_duplicados(tmp_path):
    _crv(tmp_path, [0, 50], carpeta="crv")
    _crv(tmp_path, [20, 20, 60], carpeta="crv_000010-000100")
    r = generar_indice(tmp_path)
    assert r["capturas"] == 4  # el duplicado 20/20 de la misma ventana se quita
    f = _filas((tmp_path / "tramos" / "tramo_01.md").read_text(encoding="utf-8"))
    assert [l.split("|")[2].strip() for l in f] == ["00:00:00", "00:00:20", "00:00:50", "00:01:00"]
    assert "../crv_000010-000100/frames/frame_001.jpg" in f[1]


def test_momentos_fusionados(tmp_path):
    _crv(tmp_path, [0, 60])
    _jpg(tmp_path / "momentos" / "momento_00030000.png")
    (tmp_path / "momentos" / "momentos.json").write_text(json.dumps(
        {"video": "d.mp4", "momentos": [{"archivo": "momento_00030000.png", "segundo": 30.0,
                                         "tiempo": "00:00:30.000", "motivo": "ver boton"}]}), encoding="utf-8")
    _trans(tmp_path, [(31, "boton", 1)], 90)
    r = generar_indice(tmp_path)
    assert r["capturas"] == 3
    f = _filas((tmp_path / "tramos" / "tramo_01.md").read_text(encoding="utf-8"))
    assert "momento: ver boton" in f[1]
    assert "(../momentos/momento_00030000.png)" in f[1]
    assert "boton" in f[1]


def test_error_si_no_hay_nada(tmp_path):
    with pytest.raises(FotogramaError):
        generar_indice(tmp_path)
