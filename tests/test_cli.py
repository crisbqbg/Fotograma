"""Pruebas de cli.main: codigos de salida y mensajes, sin trazas."""
from __future__ import annotations

import json

import pytest
import yaml
from PIL import Image

from fotograma.cli import main


def _png(ruta, ancho=400, alto=200):
    Image.new("RGB", (ancho, alto), (220, 220, 220)).save(ruta)
    return ruta


def _guia(tmp_path, pasos=None, **extra):
    _png(tmp_path / "a.png")
    datos = {"titulo": "Guia CLI", "pasos": pasos or [{"titulo": "Uno", "imagen": "a.png"}]}
    datos.update(extra)
    ruta = tmp_path / "guia.yaml"
    ruta.write_text(yaml.safe_dump(datos, allow_unicode=True), encoding="utf-8")
    return ruta


def test_guia_validar_ok(tmp_path, capsys):
    assert main(["guia", str(_guia(tmp_path)), "--validar"]) == 0
    out = capsys.readouterr()
    assert "valida" in out.out
    assert not (tmp_path / "salida").exists()


def test_guia_validar_con_errores(tmp_path, capsys):
    ruta = _guia(tmp_path, pasos=[{"titulo": "x", "imagen": "a.png", "anotacion": []}, {"titulo": "y"}],
                 autro="z")
    assert main(["guia", str(ruta), "--validar"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("error:")
    assert "anotacion" in err and "autro" in err
    assert "Traceback" not in err


def test_guia_formatos_md(tmp_path, capsys):
    ruta = _guia(tmp_path)
    assert main(["guia", str(ruta), "--formatos", "md"]) == 0
    assert "md:" in capsys.readouterr().out
    assert (tmp_path / "salida" / "guia.md").is_file()
    assert not (tmp_path / "salida" / "guia.html").exists()
    assert not (tmp_path / "salida" / "guia.docx").exists()


def test_guia_formato_desconocido(tmp_path, capsys):
    assert main(["guia", str(_guia(tmp_path)), "--formatos", "pdf"]) == 1
    assert "Formatos desconocidos" in capsys.readouterr().err


def test_guia_avisa_coordenadas_fuera(tmp_path, capsys):
    ruta = _guia(tmp_path, pasos=[{"titulo": "x", "imagen": "a.png",
                                   "anotaciones": [{"tipo": "marcador", "en": [9000, 1]}]}])
    assert main(["guia", str(ruta), "--formatos", "md"]) == 0
    assert "AVISO" in capsys.readouterr().err


def test_guia_archivo_inexistente(tmp_path, capsys):
    assert main(["guia", str(tmp_path / "nada.yaml")]) == 1
    assert "Traceback" not in capsys.readouterr().err


def test_rejilla(tmp_path, capsys):
    img = _png(tmp_path / "c.png", 640, 360)
    assert main(["rejilla", str(img), "--paso", "50"]) == 0
    assert "640x360" in capsys.readouterr().out
    with Image.open(tmp_path / "c.rejilla.png") as im:
        assert im.size == (640, 360)


def test_rejilla_con_salida(tmp_path):
    img = _png(tmp_path / "c.png")
    assert main(["rejilla", str(img), "-o", str(tmp_path / "r.png")]) == 0
    assert (tmp_path / "r.png").is_file()


def test_anotar_con_lista(tmp_path, capsys):
    img = _png(tmp_path / "c.png")
    lista = tmp_path / "an.yaml"
    lista.write_text(yaml.safe_dump([{"tipo": "recuadro", "caja": [10, 10, 80, 40]}]), encoding="utf-8")
    assert main(["anotar", str(img), str(lista)]) == 0
    assert "anotada" in capsys.readouterr().out
    assert (tmp_path / "c.anotada.png").is_file()


def test_anotar_con_recorte_y_ancho_max(tmp_path):
    img = _png(tmp_path / "c.png")
    datos = tmp_path / "an.json"
    datos.write_text(json.dumps({"recorte": [0, 0, 200, 100],
                                 "anotaciones": [{"tipo": "marcador", "en": [50, 50]}]}), encoding="utf-8")
    assert main(["anotar", str(img), str(datos), "-o", str(tmp_path / "s.png"), "--ancho-max", "100"]) == 0
    with Image.open(tmp_path / "s.png") as im:
        assert im.size == (100, 50)


def test_anotar_avisa_fuera_de_imagen(tmp_path, capsys):
    img = _png(tmp_path / "c.png")
    lista = tmp_path / "an.json"
    lista.write_text(json.dumps([{"tipo": "marcador", "en": [5000, 5]}]), encoding="utf-8")
    assert main(["anotar", str(img), str(lista)]) == 0
    assert "AVISO" in capsys.readouterr().err


def test_anotar_archivo_con_forma_invalida(tmp_path, capsys):
    img = _png(tmp_path / "c.png")
    lista = tmp_path / "an.json"
    lista.write_text("3", encoding="utf-8")
    assert main(["anotar", str(img), str(lista)]) == 1
    assert "Traceback" not in capsys.readouterr().err


def test_solo_transcripcion_y_solo_capturas_devuelve_2(tmp_path, capsys):
    assert main(["preparar", "v.mp4", str(tmp_path / "o"), "--solo-transcripcion", "--solo-capturas"]) == 2
    assert "se excluyen" in capsys.readouterr().err
    assert not (tmp_path / "o").exists()


def test_capturar_sin_en_ni_momentos(tmp_path, capsys):
    assert main(["capturar", "v.mp4", str(tmp_path / "o")]) == 1
    err = capsys.readouterr().err
    assert "--en" in err and "Traceback" not in err


def test_indice_carpeta_vacia(tmp_path, capsys):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    assert main(["indice", str(vacia)]) == 1
    assert "no hay transcripcion.json ni capturas" in capsys.readouterr().err


def test_indice_carpeta_inexistente(tmp_path, capsys):
    assert main(["indice", str(tmp_path / "no")]) == 1
    assert "No existe la carpeta" in capsys.readouterr().err


def test_sin_comando_es_error_de_argparse():
    with pytest.raises(SystemExit) as e:
        main([])
    assert e.value.code == 2


def test_version(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    assert "fotograma" in capsys.readouterr().out


# ---- regresiones de la revision

def test_anotar_redondeo_texto_no_da_traza(tmp_path, capsys):
    img = _png(tmp_path / "a.png")
    datos = tmp_path / "an.yaml"
    datos.write_text("- {tipo: recuadro, caja: [10, 10, 50, 50], redondeo: '10'}\n", encoding="utf-8")
    assert main(["anotar", str(img), str(datos)]) == 1
    err = capsys.readouterr().err
    assert "error:" in err and "redondeo" in err and "Traceback" not in err


def test_anotar_imagen_inexistente_o_no_imagen(tmp_path, capsys):
    datos = tmp_path / "an.yaml"
    datos.write_text("[]\n", encoding="utf-8")
    assert main(["anotar", str(tmp_path / "no.png"), str(datos)]) == 1
    assert "error:" in capsys.readouterr().err
    falsa = tmp_path / "x.png"
    falsa.write_bytes(b"esto no es una imagen")
    assert main(["anotar", str(falsa), str(datos)]) == 1
    assert "error:" in capsys.readouterr().err
    assert main(["rejilla", str(tmp_path / "no.png")]) == 1
    assert "error:" in capsys.readouterr().err
    assert main(["rejilla", str(falsa)]) == 1
    assert "error:" in capsys.readouterr().err


def test_anotar_claves_desconocidas(tmp_path, capsys):
    img = _png(tmp_path / "a.png")
    datos = tmp_path / "an.yaml"
    datos.write_text("anotacion: []\nrecorte: [0, 0, 10, 10]\n", encoding="utf-8")
    assert main(["anotar", str(img), str(datos)]) == 1
    err = capsys.readouterr().err
    assert "anotacion" in err and "recorte, anotaciones" in err


def test_anotar_avisa_si_cae_fuera_del_recorte(tmp_path, capsys):
    img = _png(tmp_path / "a.png", 400, 200)
    datos = tmp_path / "an.yaml"
    datos.write_text("recorte: [200, 100, 100, 50]\nanotaciones:\n  - {tipo: recuadro, caja: [10, 10, 30, 30]}\n",
                     encoding="utf-8")
    assert main(["anotar", str(img), str(datos)]) == 0
    assert "fuera del recorte" in capsys.readouterr().err


def test_archivo_de_datos_utf16_da_error_claro(tmp_path, capsys):
    img = _png(tmp_path / "a.png")
    datos = tmp_path / "an.yaml"
    datos.write_bytes("anotaciones: []\n".encode("cp1252") + "# ñ\n".encode("cp1252"))
    assert main(["anotar", str(img), str(datos)]) == 1
    assert "UTF-8" in capsys.readouterr().err
