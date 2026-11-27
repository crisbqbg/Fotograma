import json
import subprocess
from pathlib import Path

import pytest

from fotograma import capturas
from fotograma.util import FotogramaError, buscar_programa

from _ayuda_video import hacer_video


def test_nombre_carpeta():
    assert capturas.nombre_carpeta() == "crv"
    assert capturas.nombre_carpeta("1:30", "5:00") == "crv_000130-000500"
    assert capturas.nombre_carpeta(90, 300) == "crv_000130-000500"
    assert capturas.nombre_carpeta("01:02:03", 7200) == "crv_010203-020000"
    assert capturas.nombre_carpeta(desde=30) == "crv_000030-fin"
    assert capturas.nombre_carpeta(hasta=30) == "crv_000000-000030"


def test_comando_basico():
    cmd = capturas._comando_crv(["crv"], "v.mp4", "salida/crv")
    assert cmd[:4] == ["crv", "v.mp4", "-o", "salida/crv"]
    for bandera in ("--overwrite", "--no-transcribe", "--report"):
        assert bandera in cmd
    assert cmd[cmd.index("--frame-width") + 1] == "1920"
    assert cmd[cmd.index("--dedup-window") + 1] == "1"
    assert cmd[cmd.index("--max-frames") + 1] == "150"
    assert "--from" not in cmd and "--to" not in cmd and "--scene" not in cmd


def test_comando_con_ventana_y_escena():
    cmd = capturas._comando_crv(["py", "-m", "claude_real_video"], "v.mp4", "d", max_capturas=20,
                                ancho=1280, desde="1:30", hasta=300.5, escena=0.2)
    assert cmd[cmd.index("--from") + 1] == "90"
    assert cmd[cmd.index("--to") + 1] == "300.5"
    assert cmd[cmd.index("--scene") + 1] == "0.2"
    assert cmd[cmd.index("--max-frames") + 1] == "20"
    assert cmd[cmd.index("--frame-width") + 1] == "1280"


def test_ventana_invalida(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    with pytest.raises(FotogramaError):
        capturas.capturar_cambios(v, tmp_path / "s", desde=100, hasta=50)


def test_video_inexistente(tmp_path):
    with pytest.raises(FotogramaError):
        capturas.capturar_cambios(tmp_path / "no.mp4", tmp_path / "s")


@pytest.mark.lento
def test_corrida_real_de_crv(tmp_path):
    if buscar_programa("ffmpeg") is None:
        pytest.skip("falta ffmpeg")
    try:
        capturas._buscar_crv()
    except FotogramaError:
        pytest.skip("falta crv")
    video = hacer_video(tmp_path / "v.mp4")
    carpeta = capturas.capturar_cambios(video, tmp_path / "salida", max_capturas=5, ancho=320)
    assert carpeta.name == "crv"
    datos = json.loads((carpeta / "frames.json").read_text(encoding="utf-8"))
    assert 1 <= len(datos["frames"]) <= 5
    assert not (carpeta / "source.mp4").exists()


def test_nombre_carpeta_con_milisegundos():
    a = capturas.nombre_carpeta(2, 3.5)
    b = capturas.nombre_carpeta(2, 3.2)
    assert a == "crv_000002-000003_500" and b == "crv_000002-000003_200" and a != b
    assert capturas.nombre_carpeta(2, 3) == "crv_000002-000003"
    assert ":" not in a


@pytest.mark.lento
def test_ancho_no_agranda_el_video(tmp_path, monkeypatch):
    if buscar_programa("ffmpeg") is None:
        pytest.skip("falta ffmpeg")
    video = hacer_video(tmp_path / "v.mp4", 2)  # 320x240
    comandos = []

    real = subprocess.run

    def falso(cmd, **k):
        if "-o" not in cmd:  # ffprobe de dimensiones_video: va de verdad
            return real(cmd, **k)
        comandos.append(cmd)
        carpeta = Path(cmd[cmd.index("-o") + 1])
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "frames.json").write_text("{}", encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(capturas, "_buscar_crv", lambda: ["crv"])
    monkeypatch.setattr(capturas.subprocess, "run", falso)
    capturas.capturar_cambios(video, tmp_path / "s")  # pide 1920, el video mide 320
    assert comandos[0][comandos[0].index("--frame-width") + 1] == "320"
    capturas.capturar_cambios(video, tmp_path / "s", ancho=200)
    assert comandos[1][comandos[1].index("--frame-width") + 1] == "200"
