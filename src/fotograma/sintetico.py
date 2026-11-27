"""Video sintetico de una app inventada ("Agenda de tareas"), sin datos reales.

Sirve para probar la herramienta y para la guia de ejemplo sin depender de un video de verdad.
Las pantallas se dibujan con Pillow y se devuelven junto con las cajas REALES de cada elemento
dibujado, para que las anotaciones de la guia y de los tests caigan en el sitio correcto aunque
cambie la fuente. Todo es determinista: sin aleatoriedad, mismas cajas siempre.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import util
from .util import FotogramaError

ANCHO = 1280
ALTO = 720
FPS = 10
SEGUNDOS_PANTALLA = 4.0
NOMBRE_APP = "Agenda de tareas"

# Colores (RGB). Se exportan para que los tests comprueben que las cajas caen sobre el elemento.
COLOR_FONDO = (240, 242, 246)
COLOR_BARRA = (43, 76, 126)
COLOR_BOTON = (46, 158, 91)
COLOR_BOTON_SECUNDARIO = (200, 204, 212)
COLOR_TARJETA = (255, 255, 255)
COLOR_TEXTO = (33, 37, 41)
COLOR_TEXTO_SUAVE = (110, 117, 125)
COLOR_BORDE = (190, 196, 206)
COLOR_DESTACADO = (222, 244, 231)

PANTALLAS = ["lista", "formulario_vacio", "prioridad_abierta", "formulario_lleno", "confirmacion"]

NARRACIONES = {
    "lista": "Esta es la agenda de tareas. Para crear una tarea, pulsa el botón Nueva tarea.",
    "formulario_vacio": "Se abre un formulario vacío con los campos Título, Fecha y Prioridad.",
    "prioridad_abierta": "En Prioridad puedes elegir entre alta, media o baja.",
    "formulario_lleno": "Con los datos completos, pulsa el botón Guardar.",
    "confirmacion": "Listo. Aparece el mensaje Tarea guardada y la tarea nueva en la lista.",
}

TAREAS = [
    ("Comprar café para la oficina", "02/12/2026", "Media"),
    ("Revisar el informe mensual", "03/12/2026", "Alta"),
    ("Llamar al proveedor de papel", "05/12/2026", "Baja"),
    ("Preparar la reunión del lunes", "07/12/2026", "Alta"),
    ("Regar las plantas", "09/12/2026", "Baja"),
]
TAREA_NUEVA = ("Enviar la factura del mes", "15/12/2026", "Alta")

_FUENTES = [
    "DejaVuSans.ttf", "arial.ttf", "segoeui.ttf", "Helvetica.ttc", "Arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial.ttf",
]
_FUENTES_NEGRITA = [
    "DejaVuSans-Bold.ttf", "arialbd.ttf", "segoeuib.ttf",
    "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]
_cache_fuentes: dict[tuple[int, bool], ImageFont.ImageFont] = {}


def _fuente(tam: int, negrita: bool = False):
    """TrueType comun si hay alguno; si no, la fuente por defecto de Pillow a ese tamano."""
    clave = (tam, negrita)
    if clave in _cache_fuentes:
        return _cache_fuentes[clave]
    fuente = None
    for nombre in (_FUENTES_NEGRITA if negrita else []) + _FUENTES:
        try:
            fuente = ImageFont.truetype(nombre, tam)
            break
        except OSError:
            continue
    if fuente is None:
        fuente = ImageFont.load_default(size=tam)
    _cache_fuentes[clave] = fuente
    return fuente


def _texto(d: ImageDraw.ImageDraw, xy, texto, tam=22, color=COLOR_TEXTO, negrita=False, ancla="lm"):
    d.text(xy, texto, font=_fuente(tam, negrita), fill=color, anchor=ancla)


def _caja(x: int, y: int, w: int, h: int) -> list[int]:
    return [x, y, w, h]


def _rect(d: ImageDraw.ImageDraw, caja, relleno, borde=None, radio=8, grosor=2):
    x, y, w, h = caja
    d.rounded_rectangle([x, y, x + w - 1, y + h - 1], radius=radio, fill=relleno, outline=borde,
                        width=grosor if borde else 0)


def _boton(d, caja, etiqueta, color, color_texto=(255, 255, 255)):
    _rect(d, caja, color, radio=8)
    x, y, w, h = caja
    _texto(d, (x + w // 2, y + h // 2), etiqueta, 22, color_texto, negrita=True, ancla="mm")


def _barra(d) -> dict[str, list[int]]:
    """Barra superior con el nombre de la app y el boton "Nueva tarea" a la derecha."""
    d.rectangle([0, 0, ANCHO, 63], fill=COLOR_BARRA)
    _texto(d, (32, 32), NOMBRE_APP, 30, (255, 255, 255), negrita=True)
    boton = _caja(1060, 12, 180, 40)
    _boton(d, boton, "Nueva tarea", COLOR_BOTON)
    return {"barra_superior": _caja(0, 0, ANCHO, 64), "boton_nueva_tarea": boton}


def _fila_tarea(d, y, tarea, destacada=False):
    caja = _caja(40, y, 1200, 64)
    _rect(d, caja, COLOR_DESTACADO if destacada else COLOR_TARJETA, COLOR_BORDE)
    d.rectangle([64, y + 20, 87, y + 43], outline=COLOR_BORDE, width=2)
    _texto(d, (112, y + 32), tarea[0], 24)
    _texto(d, (820, y + 32), tarea[1], 20, COLOR_TEXTO_SUAVE)
    _texto(d, (1040, y + 32), f"Prioridad {tarea[2].lower()}", 20, COLOR_TEXTO_SUAVE)
    return caja


def _lista(d, y0, tareas, destacar_primera=False) -> dict[str, list[int]]:
    elementos: dict[str, list[int]] = {}
    for i, t in enumerate(tareas):
        caja = _fila_tarea(d, y0 + i * 76, t, destacada=destacar_primera and i == 0)
        if destacar_primera and i == 0:
            elementos["tarea_nueva"] = caja
    elementos["lista_tareas"] = _caja(40, y0, 1200, len(tareas) * 76 - 12)
    return elementos


def _campo(d, y, etiqueta, valor="", flecha=False) -> list[int]:
    _texto(d, (380, y - 16), etiqueta, 20, COLOR_TEXTO_SUAVE)
    caja = _caja(380, y, 520, 48)
    _rect(d, caja, (255, 255, 255), COLOR_BORDE, radio=6)
    if valor:
        _texto(d, (396, y + 24), valor, 22)
    if flecha:
        d.polygon([(870, y + 18), (886, y + 18), (878, y + 30)], fill=COLOR_TEXTO_SUAVE)
    return caja


def _formulario(d, titulo="", fecha="", prioridad="", menu=False) -> dict[str, list[int]]:
    panel = _caja(340, 100, 600, 600)
    _rect(d, panel, COLOR_TARJETA, COLOR_BORDE, radio=12)
    _texto(d, (380, 140), "Nueva tarea", 30, COLOR_TEXTO, negrita=True)
    elementos = {
        "formulario": panel,
        "campo_titulo": _campo(d, 210, "Título", titulo),
        "campo_fecha": _campo(d, 310, "Fecha", fecha),
        "campo_prioridad": _campo(d, 410, "Prioridad", prioridad, flecha=True),
    }
    guardar = _caja(380, 610, 150, 48)
    cancelar = _caja(550, 610, 150, 48)
    _boton(d, guardar, "Guardar", COLOR_BOTON)
    _boton(d, cancelar, "Cancelar", COLOR_BOTON_SECUNDARIO, COLOR_TEXTO)
    elementos["boton_guardar"] = guardar
    elementos["boton_cancelar"] = cancelar
    if menu:
        menu_caja = _caja(380, 462, 520, 120)
        _rect(d, menu_caja, (255, 255, 255), COLOR_BORDE, radio=6)
        for i, opcion in enumerate(("Alta", "Media", "Baja")):
            _texto(d, (396, 462 + 20 + i * 40), opcion, 22)
            elementos[f"opcion_{opcion.lower()}"] = _caja(382, 464 + i * 40, 516, 36)
        elementos["menu_prioridad"] = menu_caja
    return elementos


def dibujar_pantalla(nombre: str) -> tuple[Image.Image, dict[str, list[int]]]:
    """Dibuja una pantalla (1280x720) y devuelve (imagen RGB, cajas [x, y, w, h] por elemento).

    Es una funcion pura (sin ffmpeg ni disco) para poder probarla rapido y reutilizar las cajas.
    """
    if nombre not in PANTALLAS:
        raise FotogramaError(f"Pantalla desconocida: {nombre!r}. Validas: {', '.join(PANTALLAS)}")
    imagen = Image.new("RGB", (ANCHO, ALTO), COLOR_FONDO)
    d = ImageDraw.Draw(imagen)
    elementos = _barra(d)
    if nombre == "lista":
        _texto(d, (40, 100), "Mis tareas", 28, COLOR_TEXTO, negrita=True)
        elementos.update(_lista(d, 130, TAREAS))
    elif nombre == "formulario_vacio":
        elementos.update(_formulario(d))
    elif nombre == "prioridad_abierta":
        elementos.update(_formulario(d, "Enviar la factura del mes", "15/12/2026", menu=True))
    elif nombre == "formulario_lleno":
        elementos.update(_formulario(d, TAREA_NUEVA[0], TAREA_NUEVA[1], TAREA_NUEVA[2]))
    else:  # confirmacion
        mensaje = _caja(440, 76, 400, 52)
        _rect(d, mensaje, COLOR_BOTON, radio=8)
        _texto(d, (640, 102), "Tarea guardada", 24, (255, 255, 255), negrita=True, ancla="mm")
        elementos["mensaje_guardada"] = mensaje
        elementos.update(_lista(d, 150, [TAREA_NUEVA] + TAREAS[:4], destacar_primera=True))
    return imagen, elementos


# ---------------------------------------------------------------------------------------------
# Voz (opcional)
# ---------------------------------------------------------------------------------------------

_PS_VOZ = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'es*' } | Select-Object -First 1
if (-not $v) { exit 3 }
$s.SelectVoice($v.VoiceInfo.Name)
$s.SetOutputToWaveFile($env:FOTOGRAMA_TTS_SALIDA)
$s.Speak($env:FOTOGRAMA_TTS_TEXTO)
$s.Dispose()
Write-Output $v.VoiceInfo.Name
"""


def _voz_windows(texto: str, destino: Path) -> str | None:
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        return None
    env = dict(os.environ, FOTOGRAMA_TTS_TEXTO=texto, FOTOGRAMA_TTS_SALIDA=str(destino))
    try:
        r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", _PS_VOZ],
                           capture_output=True, text=True, env=env, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not destino.is_file():
        return None
    lineas = r.stdout.strip().splitlines()
    return lineas[-1].strip() if lineas else "es"


def _voz_macos(texto: str, destino: Path) -> str | None:
    say = shutil.which("say")
    if not say:
        return None
    voz = None
    try:
        r = subprocess.run([say, "-v", "?"], capture_output=True, text=True, timeout=30)
        for linea in r.stdout.splitlines():
            partes = linea.split()
            # Formato: "Monica   es_ES    # Hola ..." (el nombre puede llevar espacios)
            for i, p in enumerate(partes):
                if p.startswith("es_") or p.startswith("es-"):
                    voz = " ".join(partes[:i]).strip()
                    break
            if voz:
                break
        if not voz:
            return None
        subprocess.run([say, "-v", voz, "-o", str(destino), texto], capture_output=True,
                       timeout=120, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return voz if destino.is_file() else None


def _voz_linux(texto: str, destino: Path) -> str | None:
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if not espeak:
        return None
    try:
        subprocess.run([espeak, "-v", "es", "-w", str(destino), texto], capture_output=True,
                       timeout=120, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return "espeak es" if destino.is_file() else None


def _sintetizar(texto: str, destino: Path) -> str | None:
    """Narra `texto` en espanol en `destino`. Devuelve el nombre de la voz o None si no hay TTS."""
    if sys.platform == "win32":
        return _voz_windows(texto, destino)
    if sys.platform == "darwin":
        return _voz_macos(texto, destino)
    return _voz_linux(texto, destino)


# ---------------------------------------------------------------------------------------------
# Video
# ---------------------------------------------------------------------------------------------

def _ffmpeg(ffmpeg: str, args: list[str], cwd: Path) -> None:
    r = subprocess.run([ffmpeg, "-y", "-loglevel", "error", *args], cwd=cwd,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise FotogramaError(f"ffmpeg fallo al armar el video sintetico: {r.stderr.strip()[:500]}")


def generar_video(carpeta: str | os.PathLike, narrar: bool = False) -> dict:
    """Escribe `demo.mp4` y `pantallas.json` en `carpeta` y devuelve el contenido de este ultimo.

    Con `narrar=True` y TTS local en espanol, cada pantalla lleva una frase al inicio (la pantalla
    se alarga si la frase es mas larga que 4 s); si no hay TTS el audio queda en silencio y
    `narrado` es False. La pista de audio existe siempre para que el video se parezca a uno real.
    """
    ffmpeg = util.requerir_programa("ffmpeg")
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)

    imagenes = [dibujar_pantalla(n) for n in PANTALLAS]

    with tempfile.TemporaryDirectory(prefix="fotograma_sintetico_") as tmp_txt:
        tmp = Path(tmp_txt)
        duraciones = [SEGUNDOS_PANTALLA] * len(PANTALLAS)
        voces: list[Path | None] = [None] * len(PANTALLAS)
        voz_usada: str | None = None

        if narrar:
            for i, nombre in enumerate(PANTALLAS):
                destino = tmp / f"voz_{i}.wav"
                voz = _sintetizar(NARRACIONES[nombre], destino)
                if voz is None:
                    # Sin TTS en espanol: todo en silencio, para no mezclar pantallas con y sin voz.
                    voces = [None] * len(PANTALLAS)
                    duraciones = [SEGUNDOS_PANTALLA] * len(PANTALLAS)
                    voz_usada = None
                    break
                voz_usada = voz
                voces[i] = destino
                duraciones[i] = max(SEGUNDOS_PANTALLA, util.duracion_video(destino) + 0.6)
        narrado = any(v is not None for v in voces)

        lineas = []
        for i, (img, _) in enumerate(imagenes):
            nombre_png = f"p{i}.png"
            img.save(tmp / nombre_png)
            lineas.append(f"file '{nombre_png}'")
            lineas.append(f"duration {duraciones[i]:.3f}")
        lineas.append(f"file 'p{len(imagenes) - 1}.png'")  # el concat ignora la ultima duracion
        (tmp / "lista.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")

        entradas = ["-f", "concat", "-safe", "0", "-i", "lista.txt"]
        filtros = []
        for i, d in enumerate(duraciones):
            if voces[i] is not None:
                entradas += ["-i", voces[i].name]
                n = sum(1 for v in voces[: i + 1] if v is not None)  # la entrada 0 es el video
                filtros.append(f"[{n}:a]aresample=44100,aformat=channel_layouts=mono,"
                               f"apad=whole_dur={d:.3f}[a{i}]")
            else:
                filtros.append(f"anullsrc=r=44100:cl=mono:d={d:.3f}[a{i}]")
        union = "".join(f"[a{i}]" for i in range(len(duraciones)))
        filtros.append(f"{union}concat=n={len(duraciones)}:v=0:a=1[aout]")
        total = sum(duraciones)

        _ffmpeg(ffmpeg, [
            *entradas,
            "-filter_complex", ";".join(filtros),
            "-map", "0:v", "-map", "[aout]",
            "-vf", f"fps={FPS},format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
            "-c:a", "aac", "-b:a", "64k", "-ar", "44100", "-ac", "1",
            "-t", f"{total:.3f}", "-movflags", "+faststart",
            "demo.mp4",
        ], cwd=tmp)
        shutil.move(str(tmp / "demo.mp4"), str(carpeta / "demo.mp4"))

    pantallas = []
    t = 0.0
    for (nombre, (_, elementos)), d in zip(zip(PANTALLAS, imagenes), duraciones):
        pantallas.append({
            "nombre": nombre,
            "desde": round(t, 3),
            "hasta": round(t + d, 3),
            "narracion": NARRACIONES[nombre],
            "elementos": elementos,
        })
        t += d
    datos = {"video": "demo.mp4", "ancho": ANCHO, "alto": ALTO, "narrado": narrado,
             "voz": voz_usada if narrado else None, "pantallas": pantallas}
    util.escribir_json(carpeta / "pantallas.json", datos)
    return datos
