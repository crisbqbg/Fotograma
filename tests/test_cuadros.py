import json

import pytest
from PIL import Image

from fotograma import cuadros
from fotograma.util import FotogramaError, buscar_programa

from _ayuda_video import hacer_video


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    if buscar_programa("ffmpeg") is None:
        pytest.skip("falta ffmpeg")
    return hacer_video(tmp_path_factory.mktemp("v") / "demo.mp4")


@pytest.mark.lento
def test_extraer_cuadro(video, tmp_path):
    ruta = cuadros.extraer_cuadro(video, 1.5, tmp_path / "x" / "c.png")
    assert ruta.is_file()
    with Image.open(ruta) as im:
        assert im.size == (320, 240)


@pytest.mark.lento
def test_segundo_fuera_de_rango(video, tmp_path):
    with pytest.raises(FotogramaError, match="pasa de la duracion"):
        cuadros.extraer_cuadro(video, 99, tmp_path / "c.png")


@pytest.mark.lento
def test_extraer_momentos_y_fusion(video, tmp_path):
    r = cuadros.extraer_momentos(video, [2, 1, 1, {"segundo": 0.5, "motivo": "inicio"}], tmp_path)
    assert [m["segundo"] for m in r] == [0.5, 1, 2]
    assert r[0]["archivo"] == "momento_00000500.png"
    assert r[0]["motivo"] == "inicio"
    carpeta = tmp_path / "momentos"
    assert (carpeta / "momento_00002000.png").is_file()
    # segunda corrida: 2 ya existe, 3 es nuevo
    r2 = cuadros.extraer_momentos(video, [2, 3], tmp_path)
    assert [m["segundo"] for m in r2] == [0.5, 1, 2, 3]
    datos = json.loads((carpeta / "momentos.json").read_text(encoding="utf-8"))
    assert datos["video"] == "demo.mp4"
    assert len(datos["momentos"]) == 4
    assert datos["momentos"][0]["tiempo"] == "00:00:00.500"


@pytest.mark.lento
def test_tope(video, tmp_path):
    with pytest.raises(FotogramaError, match="--tope"):
        cuadros.extraer_momentos(video, [0.1, 0.2, 0.3], tmp_path, tope=2)
    assert not (tmp_path / "momentos").exists()


@pytest.mark.lento
def test_momento_fuera_de_rango(video, tmp_path):
    with pytest.raises(FotogramaError):
        cuadros.extraer_momentos(video, [1, 50], tmp_path)


def test_leer_momentos_json(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps([1, "0:02", {"tiempo": "00:00:03.5", "motivo": "x"}]), encoding="utf-8")
    assert cuadros.leer_momentos(p) == [
        {"segundo": 1.0, "motivo": None}, {"segundo": 2.0, "motivo": None},
        {"segundo": 3.5, "motivo": "x"}]


def test_leer_momentos_yaml_y_clave(tmp_path):
    p = tmp_path / "m.yaml"
    p.write_text("momentos:\n  - {tiempo: '00:00:12.5', motivo: abrir}\n  - 20\n", encoding="utf-8")
    assert cuadros.leer_momentos(p) == [{"segundo": 12.5, "motivo": "abrir"},
                                        {"segundo": 20.0, "motivo": None}]


def test_leer_momentos_errores(tmp_path):
    p = tmp_path / "m.json"
    p.write_text('{"otra": []}', encoding="utf-8")
    with pytest.raises(FotogramaError):
        cuadros.leer_momentos(p)
    p.write_text('[{"motivo": "sin tiempo"}]', encoding="utf-8")
    with pytest.raises(FotogramaError):
        cuadros.leer_momentos(p)
    p.write_text('"hola"', encoding="utf-8")
    with pytest.raises(FotogramaError):
        cuadros.leer_momentos(p)


@pytest.mark.lento
@pytest.mark.parametrize("segundo", [2.92, 2.95, 3])
def test_cuadro_cerca_del_final(tmp_path, segundo):
    if buscar_programa("ffmpeg") is None:
        pytest.skip("falta ffmpeg")
    v = hacer_video(tmp_path / "corto.mp4", 3)
    ruta = cuadros.extraer_cuadro(v, segundo, tmp_path / "c.png")
    with Image.open(ruta) as im:
        assert im.size == (320, 240)


def test_error_cerca_del_final_es_claro(tmp_path, monkeypatch):
    class R:
        returncode = 0
        stderr = "Output file is empty"

    monkeypatch.setattr(cuadros.subprocess, "run", lambda *a, **k: R())
    with pytest.raises(FotogramaError) as e:
        cuadros._ejecutar("ffmpeg", "v.mp4", 2.95, tmp_path / "c.png", duracion=3.0)
    assert "cerca del final del video (duracion 3.00 s)" in str(e.value)
    assert "Output file is empty" in str(e.value)
