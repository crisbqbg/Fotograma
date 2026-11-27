"""Utilidades compartidas: tiempos, busqueda de ffmpeg y lectura de JSON/YAML."""
from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


class FotogramaError(Exception):
    """Error esperado (falta algo, entrada mala). La CLI lo muestra sin traza."""


def hhmmss(segundos: float, separador: str = ".") -> str:
    """00:01:05.250 (o con coma para SRT)."""
    ms = int(round(max(0.0, segundos) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{separador}{ms:03d}"


def corto(segundos: float) -> str:
    """00:01:05 (sin milisegundos), para tablas."""
    return hhmmss(segundos)[:8]


def parse_tiempo(valor: str | int | float) -> float:
    """Acepta 90, 90.5, "90", "1:30", "01:30.5", "00:01:30.5" y "00:01:30,5". Devuelve segundos."""
    if isinstance(valor, (int, float)):
        if valor < 0:
            raise FotogramaError(f"Tiempo negativo: {valor}")
        return float(valor)
    texto = str(valor).strip().replace(",", ".")
    if not texto:
        raise FotogramaError("Tiempo vacio")
    partes = texto.split(":")
    if len(partes) > 3:
        raise FotogramaError(f"Tiempo no valido: {valor!r}")
    try:
        numeros = [float(p) for p in partes]
    except ValueError:
        raise FotogramaError(f"Tiempo no valido: {valor!r}") from None
    total = 0.0
    for n in numeros:
        total = total * 60 + n
    if total < 0:
        raise FotogramaError(f"Tiempo negativo: {valor!r}")
    return total


def _candidatos_windows(nombre: str) -> list[str]:
    """Donde deja winget ffmpeg aunque la terminal abierta todavia no lo tenga en el PATH."""
    local = os.environ.get("LOCALAPPDATA", "")
    if not local:
        return []
    patrones = [
        os.path.join(local, "Microsoft", "WinGet", "Links", f"{nombre}.exe"),
        os.path.join(local, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "*", "bin", f"{nombre}.exe"),
    ]
    encontrados: list[str] = []
    for p in patrones:
        encontrados.extend(sorted(glob.glob(p)))
    return encontrados


def buscar_programa(nombre: str = "ffmpeg") -> str | None:
    """Ruta de ffmpeg/ffprobe: variable FOTOGRAMA_FFMPEG (para ffmpeg), PATH y, en Windows, winget."""
    if nombre == "ffmpeg" and os.environ.get("FOTOGRAMA_FFMPEG"):
        return os.environ["FOTOGRAMA_FFMPEG"]
    ruta = shutil.which(nombre)
    if ruta:
        return ruta
    if sys.platform == "win32":
        for c in _candidatos_windows(nombre):
            if os.path.isfile(c):
                return c
    return None


def requerir_programa(nombre: str = "ffmpeg") -> str:
    ruta = buscar_programa(nombre)
    if not ruta:
        raise FotogramaError(
            f"No se encuentra {nombre}. Instalalo (Windows: winget install Gyan.FFmpeg y abre otra "
            "terminal; macOS: brew install ffmpeg; Linux: sudo apt install ffmpeg) y corre "
            "'fotograma doctor'."
        )
    return ruta


def duracion_video(video: str | os.PathLike) -> float:
    """Duracion en segundos segun ffprobe."""
    ffprobe = requerir_programa("ffprobe")
    r = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video)],
        capture_output=True, text=True,
    )
    if r.returncode != 0 or not r.stdout.strip():
        raise FotogramaError(f"ffprobe no pudo leer {video}: {r.stderr.strip()[:300]}")
    return float(r.stdout.strip())


def leer_datos(ruta: str | os.PathLike) -> object:
    """Lee .json, .yaml o .yml."""
    ruta = Path(ruta)
    if not ruta.is_file():
        raise FotogramaError(f"No existe el archivo {ruta}")
    texto = ruta.read_text(encoding="utf-8")
    if ruta.suffix.lower() in (".yaml", ".yml"):
        import yaml

        try:
            return yaml.safe_load(texto)
        except yaml.YAMLError as e:
            raise FotogramaError(f"YAML no valido en {ruta}: {e}") from None
    try:
        return json.loads(texto)
    except json.JSONDecodeError as e:
        raise FotogramaError(f"JSON no valido en {ruta}: {e}") from None


def escribir_json(ruta: str | os.PathLike, datos: object) -> None:
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
        f.write("\n")
