"""Comprueba la instalacion y dice, con el comando exacto, que falta.

Cada comprobacion es una funcion pequena que devuelve una `Comprobacion` (estado, nombre,
detalle, arreglo). Asi se pueden probar por separado y `doctor()` solo las junta e imprime.
Estados: OK, FALTA (esencial: hace fallar el doctor) y AVISO (opcional o mejorable).
"""
from __future__ import annotations

import glob
import importlib.metadata
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

from . import util

OK = "OK"
FALTA = "FALTA"
AVISO = "AVISO"

MODELO_POR_DEFECTO = "large-v3-turbo"
ESPACIO_MINIMO_GB = 3.0


class Comprobacion(NamedTuple):
    estado: str      # OK, FALTA o AVISO
    nombre: str
    detalle: str     # que se encontro (version, ruta) o que pasa
    arreglo: str     # comando o instruccion para arreglarlo ("" si esta bien)


def _comando_instalar_ffmpeg() -> str:
    """Como instalar ffmpeg segun el sistema; el doctor no lo instala solo."""
    if sys.platform == "win32":
        return "winget install Gyan.FFmpeg   (despues abre otra terminal)"
    if sys.platform == "darwin":
        return "brew install ffmpeg"
    return "sudo apt install ffmpeg"


def comprobar_python() -> Comprobacion:
    v = sys.version_info
    texto = f"{v.major}.{v.minor}.{v.micro}"
    if (v.major, v.minor) >= (3, 10):
        return Comprobacion(OK, "Python", texto, "")
    return Comprobacion(FALTA, "Python", f"{texto} (se necesita 3.10 o mayor)",
                        "Instala Python 3.10+ desde https://www.python.org/downloads/")


def comprobar_entorno_virtual() -> Comprobacion:
    """Un entorno virtual evita ensuciar el Python del sistema; sin el solo avisamos."""
    if sys.prefix != sys.base_prefix:
        return Comprobacion(OK, "Entorno virtual", sys.prefix, "")
    if sys.platform == "win32":
        arreglo = "python -m venv .venv ; .\\.venv\\Scripts\\Activate.ps1"
    else:
        arreglo = "python3 -m venv .venv && source .venv/bin/activate"
    return Comprobacion(AVISO, "Entorno virtual", "no se esta usando un entorno virtual", arreglo)


def _primera_linea_version(ruta: str) -> str:
    try:
        r = subprocess.run([ruta, "-version"], capture_output=True, text=True, timeout=20,
                           encoding="utf-8", errors="replace")
        lineas = (r.stdout or r.stderr or "").strip().splitlines()
        return lineas[0].strip() if lineas else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def comprobar_programa(nombre: str) -> Comprobacion:
    """ffmpeg / ffprobe. AVISO si solo esta en la carpeta de winget y no en el PATH."""
    ruta = util.buscar_programa(nombre)
    if not ruta:
        return Comprobacion(FALTA, nombre, "no se encuentra", _comando_instalar_ffmpeg())
    detalle = _primera_linea_version(ruta) or ruta
    en_path = shutil.which(nombre)
    if not en_path and not (nombre == "ffmpeg" and os.environ.get("FOTOGRAMA_FFMPEG")):
        return Comprobacion(AVISO, nombre, f"{detalle} (solo en la carpeta de winget, no en el PATH)",
                            "Abre otra terminal para que el PATH se actualice")
    return Comprobacion(OK, nombre, detalle, "")


def _version_paquete(distribucion: str) -> str:
    try:
        return importlib.metadata.version(distribucion)
    except importlib.metadata.PackageNotFoundError:
        return ""


def comprobar_paquete(modulo: str, distribucion: str, esencial: bool,
                      arreglo: str) -> Comprobacion:
    """Un paquete Python: `modulo` para find_spec, `distribucion` para la version."""
    try:
        presente = importlib.util.find_spec(modulo) is not None
    except (ImportError, ValueError):
        presente = False
    if presente:
        return Comprobacion(OK, distribucion, _version_paquete(distribucion) or "instalado", "")
    return Comprobacion(FALTA if esencial else AVISO, distribucion,
                        "no esta instalado" if esencial else "no esta instalado (extra \"video\")",
                        arreglo)


def comprobar_paquetes() -> list[Comprobacion]:
    base = 'pip install -e "."'
    video = 'pip install -e ".[video]"'
    return [
        comprobar_paquete("PIL", "Pillow", True, base),
        comprobar_paquete("yaml", "PyYAML", True, base),
        comprobar_paquete("docx", "python-docx", True, base),
        comprobar_paquete("faster_whisper", "faster-whisper", False, video),
        comprobar_paquete("claude_real_video", "claude-real-video", False, video),
    ]


def comprobar_crv() -> Comprobacion:
    """El ejecutable crv: junto al Python en uso (entorno virtual) o en el PATH."""
    carpeta = Path(sys.executable).parent
    for nombre in ("crv.exe", "crv"):
        candidato = carpeta / nombre
        if candidato.is_file():
            return Comprobacion(OK, "crv (ejecutable)", str(candidato), "")
    en_path = shutil.which("crv")
    if en_path:
        return Comprobacion(OK, "crv (ejecutable)", en_path, "")
    return Comprobacion(AVISO, "crv (ejecutable)", "no se encuentra (extra \"video\")",
                        'pip install -e ".[video]"')


def _carpetas_cache_hf() -> list[Path]:
    carpetas: list[Path] = []
    if os.environ.get("HF_HUB_CACHE"):
        carpetas.append(Path(os.environ["HF_HUB_CACHE"]))
    if os.environ.get("HF_HOME"):
        carpetas.append(Path(os.environ["HF_HOME"]) / "hub")
    carpetas.append(Path.home() / ".cache" / "huggingface" / "hub")
    return carpetas


def comprobar_modelo(modelo: str = MODELO_POR_DEFECTO) -> Comprobacion:
    """Si el modelo ya esta en la cache de Hugging Face; si no, se baja la primera vez."""
    for base in _carpetas_cache_hf():
        patron = str(base / f"models--*faster-whisper-{glob.escape(modelo)}*")
        hallados = glob.glob(patron)
        if hallados:
            return Comprobacion(OK, f"Modelo whisper {modelo}", hallados[0], "")
    return Comprobacion(AVISO, f"Modelo whisper {modelo}",
                        "se descargara la primera vez, unos 1,6 GB", "")


def comprobar_disco(minimo_gb: float = ESPACIO_MINIMO_GB) -> Comprobacion:
    try:
        libre = shutil.disk_usage(Path.cwd()).free / 1024 ** 3
    except OSError as e:
        return Comprobacion(AVISO, "Espacio en disco", f"no se pudo medir ({e})", "")
    texto = f"{libre:.1f} GB libres"
    if libre < minimo_gb:
        return Comprobacion(AVISO, "Espacio en disco", f"{texto} (conviene tener {minimo_gb:g} GB o mas)",
                            "Libera espacio o trabaja en otra unidad")
    return Comprobacion(OK, "Espacio en disco", texto, "")


def ejecutar_comprobaciones() -> list[Comprobacion]:
    resultados = [
        comprobar_python(),
        comprobar_entorno_virtual(),
        comprobar_programa("ffmpeg"),
        comprobar_programa("ffprobe"),
    ]
    resultados.extend(comprobar_paquetes())
    resultados.append(comprobar_crv())
    resultados.append(comprobar_modelo())
    resultados.append(comprobar_disco())
    return resultados


def _linea(c: Comprobacion) -> str:
    marca = {OK: "[ OK ]", FALTA: "[FALTA]", AVISO: "[AVISO]"}[c.estado]
    texto = f"{marca} {c.nombre}: {c.detalle}"
    if c.arreglo and c.estado != OK:
        texto += f"\n         Arreglo: {c.arreglo}"
    return texto


def doctor(verboso: bool = True) -> int:
    """Devuelve 0 si lo esencial esta y 1 si falta algo esencial.

    `verboso=False` no imprime nada (para usarlo desde otro codigo).
    """
    resultados = ejecutar_comprobaciones()
    faltan = [c for c in resultados if c.estado == FALTA]
    if verboso:
        for c in resultados:
            print(_linea(c))
        print()
        if faltan:
            print("Falta: " + ", ".join(c.nombre for c in faltan))
        else:
            avisos = sum(1 for c in resultados if c.estado == AVISO)
            extra = f" ({avisos} aviso{'s' if avisos != 1 else ''})" if avisos else ""
            print("Todo listo" + extra)
    return 1 if faltan else 0
