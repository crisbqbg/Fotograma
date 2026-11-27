# fotograma

fotograma convierte un video (una grabación de pantalla, una reunión, una demostración) en una guía con pasos y capturas anotadas. Transcribe el audio, encuentra las pantallas que importan y arma un documento listo para compartir. Todo corre en tu computador.

Sirve para:

- Escribir manuales paso a paso a partir de una grabación de pantalla.
- Hacer un informe de lo que se vio y se dijo en una grabación.
- Documentar un proceso a partir de una reunión grabada en la que alguien lo explica.

## Qué produce

- `guia.md`: Markdown con una carpeta `capturas/`.
- `guia.html`: un solo archivo con las imágenes incluidas, se puede mandar por correo o chat.
- `guia.docx`: documento de Word.
- Capturas recortadas y anotadas (recuadros, flechas, números de paso, resaltados, difuminado de datos sensibles).
- Una transcripción con tiempos (`.txt`, `.srt` y `.json`) y un `INDICE.md` que pone junto a cada captura lo que se dice hasta la siguiente.

## Requisitos

- Python 3.10 o superior.
- ffmpeg (el comando `ffmpeg` y `ffprobe` disponibles en el PATH).
- Unos 2 GB libres en disco para el modelo de transcripción (solo si vas a transcribir).

## Instalación

Clona o descarga el repositorio y, desde su carpeta:

**Windows (PowerShell)**

```powershell
powershell -ExecutionPolicy Bypass -File scripts\instalar.ps1
```

El `-ExecutionPolicy Bypass` evita que Windows bloquee el script por la política de ejecución; solo afecta a esta ejecución. Sin transcripción ni capturas por cambio de pantalla (más liviano): agrega `-SinVideo` al final.

**macOS y Linux**

```bash
bash scripts/instalar.sh
```

Sin transcripción ni capturas por cambio de pantalla: `bash scripts/instalar.sh --sin-video`.

Los scripts crean un entorno `.venv` en la carpeta del repositorio, instalan fotograma y revisan ffmpeg. No instalan ffmpeg: si falta, te dicen cómo hacerlo. Después activa el entorno (`.venv\Scripts\Activate.ps1` en Windows, `source .venv/bin/activate` en macOS y Linux) o llama al programa por su ruta.

### Comprobar la instalación

```
fotograma doctor
```

Revisa Python, ffmpeg, las dependencias y el modelo, y dice qué falta.

## Probarlo

```
fotograma ejemplo trabajo/ejemplo
```

Genera un video sintético (una "Agenda de tareas" inventada), saca sus capturas y arma la guía en menos de un minuto. Con `--narrar` le pone voz con la del sistema, si hay una, y además lo transcribe: la primera transcripción descarga el modelo de whisper (unos 1,6 GB), así que tarda más. `--sin-preparar` se salta la transcripción y las capturas. El resultado ya armado también está en el repositorio: abre `ejemplos/agenda/salida/guia.html` en el navegador.

## Uso rápido

El flujo recomendado: transcribir primero, leer, y sacar capturas solo de lo que importa.

Pon tus videos en la carpeta `trabajo/` (no se versiona; ver Privacidad).

```
# 1. Transcribir (sin capturas) y generar el índice
fotograma preparar trabajo/mi-video.mp4 trabajo/mi-video --solo-transcripcion
# lee trabajo/mi-video/transcripcion.txt e INDICE.md

# 2a. Capturas por cambio de pantalla, solo de un tramo
fotograma capturas trabajo/mi-video.mp4 trabajo/mi-video --desde 1:30 --hasta 5:00

# 2b. o cuadros exactos en los segundos que elijas
fotograma capturar trabajo/mi-video.mp4 trabajo/mi-video --en 95.5 --en 2:10

# 3. Leer coordenadas: dibuja una cuadrícula sobre la captura
fotograma rejilla trabajo/mi-video/momentos/momento_00095500.png

# 4. Vista previa de una captura anotada (lista de anotaciones o {recorte, anotaciones})
fotograma anotar captura.png anotaciones.yaml

# 5. Armar la guía desde guia.yaml
fotograma guia guia.yaml --validar        # solo comprueba
fotograma guia guia.yaml                  # md, html y docx en la carpeta salida/
fotograma guia guia.yaml --formatos md,html
```

Otros comandos: `fotograma transcribir`, `fotograma indice` y `fotograma preparar --solo-capturas`. Cada uno explica sus opciones con `-h`.

## La guía: guia.yaml

La guía es un archivo de texto con el título, los pasos y, por cada paso, de qué segundo del video sale la captura (o de qué imagen), cómo se recorta y qué se dibuja encima. Un trozo del ejemplo incluido (`ejemplos/agenda/guia.yaml`):

```yaml
titulo: Cómo crear una tarea en la Agenda de tareas
video: demo.mp4
estilo:
  color: rojo
  ancho_max: 1280
pasos:
  - seccion: Abrir el formulario
  - titulo: Pulsar Nueva tarea
    texto: En la pantalla principal, pulsa el botón **Nueva tarea**, arriba a la derecha.
    tiempo: "3.41"
    recorte: [560, 0, 720, 420]
    anotaciones:
      - {tipo: foco, caja: [1050, 4, 200, 56]}
      - {tipo: recuadro, caja: [1054, 6, 192, 52], redondeo: 10}
      - {tipo: flecha, desde: [860, 220], hasta: [1048, 50]}
      - {tipo: texto, en: [640, 228], texto: "Haz clic aquí"}
      - {tipo: numero, en: [1030, 32], valor: 1}
```

Las secciones separan y no llevan número; los pasos se numeran solos. Un paso puede llevar varias capturas con `capturas:`. La herramienta rechaza claves desconocidas, para que un error de escritura no deje una captura sin dibujar. Todos los detalles están en `docs/diseno.md`.

### Tipos de anotación

Las coordenadas son píxeles de la captura original, antes de recortar y reducir.

| tipo | campos obligatorios | opcionales | qué dibuja |
|---|---|---|---|
| `recuadro` | `caja: [x, y, w, h]` | `color`, `grosor`, `redondeo` | rectángulo hueco |
| `elipse` | `caja` | `color`, `grosor` | elipse hueca dentro de la caja |
| `flecha` | `desde: [x, y]`, `hasta: [x, y]` | `color`, `grosor` | línea con punta en `hasta` |
| `linea` | `puntos: [[x, y], ...]` (2 o más) | `color`, `grosor`, `discontinua` | polilínea |
| `numero` | `en: [x, y]`, `valor` | `color`, `tamano` | círculo relleno con el número |
| `marcador` | `en: [x, y]` | `color`, `tamano` | punto con anillo, para señalar un clic |
| `texto` | `en: [x, y]`, `texto` | `color`, `fondo`, `tamano` | rótulo con fondo |
| `resaltado` | `caja` | `color` | marcatexto translúcido |
| `foco` | `caja` | `opacidad` | oscurece todo menos la caja |
| `difuminar` | `caja` | `bloque` | pixela la caja (datos sensibles) |

Colores: `rojo`, `verde`, `azul`, `amarillo`, `naranja`, `morado`, `blanco`, `negro` o `#RRGGBB`.

## Uso con Claude Code

Abre la carpeta del repositorio con `claude`. El archivo `CLAUDE.md` y la skill de `.claude/skills/fotograma/` le enseñan a usar fotograma. Basta con decirle "haz una guía de este video" y la ruta del archivo: transcribe, lee, elige los momentos, anota y arma la guía.

## Privacidad

- Todo se procesa en tu computador. No se sube ningún video, audio ni captura.
- Lo único que se descarga de internet es el modelo de transcripción, una sola vez, desde Hugging Face.
- Los videos y las salidas no se versionan: `.gitignore` excluye los videos, el audio, la carpeta `trabajo/` y los modelos.
- Antes de compartir una guía, revisa que no muestre datos sensibles; la anotación `difuminar` sirve para ocultarlos.

## Pruebas

```
pytest -q
```

Las pruebas marcadas como lentas generan videos con ffmpeg y se saltan solas si falta. Para correr solo las rápidas: `pytest -q -m "not lento"`.

## Estructura del repositorio

```
src/fotograma/   código: cli, guia, anotar, cuadros, capturas, transcribir, indice, exportar/
tests/           pruebas con pytest (generan sus propias imágenes y videos)
ejemplos/agenda/ ejemplo ya armado: guía, preparado y salida (el video se regenera)
scripts/         instalar.ps1 e instalar.sh
docs/            diseno.md (referencia técnica) y licencias.md
.claude/skills/  skill para Claude Code
CLAUDE.md        instrucciones para Claude Code
trabajo/         tus videos y salidas (no se versiona)
```

## Licencia

MIT. Mira `LICENSE`. Las licencias de las dependencias están en [docs/licencias.md](docs/licencias.md).

## Créditos

- [claude-real-video](https://github.com/HUANGCHIHHUNGLeo/claude-real-video), para las capturas por cambio de pantalla.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper), para la transcripción local.
