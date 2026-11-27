"""Envoltorio de crv (claude-real-video): capturas por cambio de pantalla.

Por que cada parametro (medido en la herramienta de la que sale esta):
- --dedup-window 1: con la ventana por defecto (4) crv descarta VOLVER a una pantalla ya vista, y
  en un flujo paso a paso volver es un paso.
- --frame-width (ancho, 1920 por defecto): en pantalla compartida dentro de una videollamada, a
  1280 el texto pequeno (celdas, formularios) no se lee.
- --max-frames (max_capturas, 150 por defecto): tope de capturas; subirlo solo si hace falta.
- --no-transcribe: la transcripcion la hace transcribir.py, que guarda marcas por palabra.
- --report --overwrite: informe html y permite repetir la corrida en la misma carpeta.
- CRV_NO_MEMORY=1: crv guarda por defecto un indice de todo lo que ve en ~/.crv/memory.db.
- Se borra source.mp4: crv deja una copia entera del video en su carpeta.
- ffmpeg debe estar en el PATH del proceso hijo (winget no lo agrega a terminales ya abiertas).
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .util import FotogramaError, buscar_programa, dimensiones_video, hhmmss, parse_tiempo


def _buscar_crv() -> list[str]:
    """Prefijo del comando de crv: ejecutable junto al Python, en el PATH, o python -m."""
    carpeta = Path(sys.executable).parent
    nombres = ["crv.exe", "crv"] if sys.platform == "win32" else ["crv"]
    for sub in ("Scripts", "bin", ""):
        for n in nombres:
            c = carpeta / sub / n if sub else carpeta / n
            if c.is_file():
                return [str(c)]
    en_path = shutil.which("crv")
    if en_path:
        return [en_path]
    if importlib.util.find_spec("claude_real_video") is not None:
        return [sys.executable, "-m", "claude_real_video"]
    raise FotogramaError(
        'No se encuentra crv (claude-real-video). Instalalo con: pip install -e ".[video]"'
    )


def _sin_separadores(segundos: float) -> str:
    return hhmmss(segundos)[:8].replace(":", "")


def _etiqueta_tiempo(segundos: float) -> str:
    """hhmmss; con milisegundos (no enteros) se anade _mmm para que 3.5 y 3.2 no choquen."""
    texto = _sin_separadores(segundos)
    ms = int(round(max(0.0, segundos) * 1000)) % 1000
    return f"{texto}_{ms:03d}" if ms else texto


def nombre_carpeta(desde=None, hasta=None) -> str:
    """crv sin ventana; crv_000130-000500 con ventana (hhmmss sin separadores; con milisegundos,
    crv_000002-000003_500)."""
    if desde is None and hasta is None:
        return "crv"
    d = _etiqueta_tiempo(parse_tiempo(desde)) if desde is not None else "000000"
    h = _etiqueta_tiempo(parse_tiempo(hasta)) if hasta is not None else "fin"
    return f"crv_{d}-{h}"


def _comando_crv(prefijo: list[str], video, destino, max_capturas: int = 150, ancho: int = 1920,
                 desde=None, hasta=None, escena: float | None = None) -> list[str]:
    """Construye la linea de comandos de crv (funcion pura, para probarla sin correr crv)."""
    cmd = [*prefijo, str(video), "-o", str(destino), "--overwrite", "--no-transcribe",
           "--frame-width", str(ancho), "--dedup-window", "1", "--max-frames", str(max_capturas),
           "--report"]
    if desde is not None:
        cmd += ["--from", f"{parse_tiempo(desde):g}"]
    if hasta is not None:
        cmd += ["--to", f"{parse_tiempo(hasta):g}"]
    if escena is not None:
        cmd += ["--scene", str(escena)]
    return cmd


def _entorno_hijo() -> dict[str, str]:
    env = {**os.environ, "CRV_NO_MEMORY": "1", "PYTHONIOENCODING": "utf-8"}
    if shutil.which("ffmpeg") is None:
        ruta = buscar_programa("ffmpeg")
        if ruta:
            env["PATH"] = str(Path(ruta).parent) + os.pathsep + env.get("PATH", "")
    return env


def capturar_cambios(video, salida, max_capturas: int = 150, ancho: int = 1920, desde=None,
                     hasta=None, escena: float | None = None) -> Path:
    """Corre crv sobre el video y devuelve la carpeta escrita (salida/crv o salida/crv_<desde>-<hasta>)."""
    video = Path(video)
    if not video.is_file():
        raise FotogramaError(f"No existe el video {video}")
    if desde is not None and hasta is not None and parse_tiempo(hasta) <= parse_tiempo(desde):
        raise FotogramaError("--hasta debe ser mayor que --desde")
    prefijo = _buscar_crv()
    # Nunca agrandar: ancho efectivo = min(pedido, nativo). Asi, hasta 1920 de ancho, las capturas
    # de crv tienen las mismas coordenadas que los cuadros nativos de 'capturar'.
    ancho = min(int(ancho), dimensiones_video(video)[0])
    destino = Path(salida) / nombre_carpeta(desde, hasta)
    destino.parent.mkdir(parents=True, exist_ok=True)
    cmd = _comando_crv(prefijo, video, destino, max_capturas, ancho, desde, hasta, escena)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=_entorno_hijo())
    if r.returncode != 0:
        cola = "\n".join((r.stdout + "\n" + r.stderr).strip().splitlines()[-15:])
        raise FotogramaError(f"crv fallo (codigo {r.returncode}):\n{cola}")
    copia = destino / "source.mp4"
    if copia.exists():
        copia.unlink()
    if not (destino / "frames.json").is_file():
        raise FotogramaError(f"crv termino pero no escribio {destino / 'frames.json'}")
    return destino
