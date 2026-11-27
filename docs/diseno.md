# Diseño de fotograma

Documento de referencia para quien toque el código. Para usar la herramienta, ver `README.md` y
`CLAUDE.md`.

## 1. Qué hace

1. **Preparar** un video: transcripción local con marca de tiempo por palabra (faster-whisper),
   capturas por cambio de pantalla (claude-real-video, "crv") y un índice por tramos que pone junto
   a cada captura lo que se dice hasta la siguiente.
2. **Capturar** cuadros exactos en los segundos que importan (ffmpeg), con un tope.
3. **Anotar** capturas a partir de un archivo de instrucciones (recuadros, flechas, líneas, números
   de paso, resaltados, foco, difuminado, texto).
4. **Armar la guía**: un archivo `guia.yaml` (o `.json`) describe título, pasos, secuencias de
   capturas y anotaciones; la herramienta saca los cuadros, los anota, los recorta y exporta a
   Markdown, HTML autocontenido y Word (.docx).

Todo corre en local. Nada se sube a internet; solo se descarga una vez el modelo de whisper.

## 2. Estructura

```
src/fotograma/
  cli.py          subcomandos (argparse)
  util.py         tiempos, búsqueda de ffmpeg/ffprobe, lectura de JSON/YAML, FotogramaError
  transcribir.py  faster-whisper; el audio lo decodifica ffmpeg (no PyAV)
  capturas.py     envoltorio de crv (capturas por cambio de pantalla)
  cuadros.py      cuadros exactos con ffmpeg (momentos)
  indice.py       INDICE.md, tramos/ y hojas/ de contacto
  anotar.py       dibujo de anotaciones con Pillow, recorte, rejilla de coordenadas
  guia.py         carga y valida guia.yaml, resuelve capturas y llama a los exportadores
  exportar/
    texto.py      markdown mínimo de los textos de la guía (párrafos, listas, negrita, código)
    markdown.py   guia.md + capturas/
    html.py       guia.html autocontenido (imágenes en base64)
    docx.py       guia.docx (python-docx)
  doctor.py       comprueba la instalación y dice qué falta
  sintetico.py    video de ejemplo sintético (Pillow + ffmpeg), sin datos reales
```

## 3. Carpeta de un video preparado

```
<salida>/
  transcripcion.json   segmentos y palabras (ver 4.1)
  transcripcion.txt    una línea por segmento: [hh:mm:ss] texto
  transcripcion.srt
  crv/                 salida de crv del video entero (frames/, frames.json, report.html)
  crv_<desde>-<hasta>/ salida de crv de una ventana (--desde/--hasta), p. ej. crv_000130-000500
  momentos/            cuadros exactos (momento_<ms en 8 cifras>.png, p. ej. momento_00012500.png) y momentos.json
  hojas/               hojas de contacto (12 capturas por imagen)
  tramos/tramo_01.md   detalle de cada tramo
  INDICE.md            resumen y tabla de tramos
```

## 4. Formatos

### 4.1 transcripcion.json

```json
{"video": "demo.mp4", "modelo": "large-v3-turbo", "idioma": "es", "duracion": 21.5,
 "segundos_proceso": 12.3,
 "segmentos": [{"inicio": 0.0, "fin": 2.1, "texto": "Hola",
                "palabras": [{"inicio": 0.0, "fin": 0.4, "palabra": "Hola", "prob": 0.98}]}]}
```

`video` guarda solo el nombre del archivo, nunca la ruta (no deja rutas personales).

### 4.2 crv*/frames.json (lo escribe crv)

```json
{"frames": [{"file": "frame_001.jpg", "timestamp_sec": 0.0, "timestamp": "00:00:00.000",
             "selection_reason": "first"}]}
```

Ojo: con más de 999 capturas crv las escribe en orden de NOMBRE (frame_100, frame_1000,
frame_101). `indice.py` siempre ordena por `timestamp_sec`.

### 4.3 momentos/momentos.json

```json
{"video": "demo.mp4", "momentos": [{"archivo": "momento_00012500.png", "segundo": 12.5,
  "tiempo": "00:00:12.500", "motivo": "texto libre"}]}
```

Archivo de entrada para `fotograma capturar --momentos`: YAML o JSON con una lista de segundos o
de objetos `{tiempo: "00:00:12.5", motivo: "..."}` (o `{"momentos": [...]}`).

### 4.4 guia.yaml

```yaml
titulo: Cómo crear una tarea          # obligatorio
subtitulo: Guía rápida                # opcional
autor: Equipo de ejemplo              # opcional
fecha: 2026-11-26                     # opcional (texto libre)
video: demo.mp4                       # relativa al archivo de la guía; obligatoria si algún paso usa tiempo
introduccion: |                       # opcional, markdown mínimo
  Texto de entrada.
estilo:                               # opcional
  color: rojo                         # color por defecto de las anotaciones
  grosor: 6                           # px a 1920 de ancho; escala con la imagen
  ancho_max: 1600                     # ancho máximo de las capturas exportadas
pasos:
  - seccion: Preparación              # separador: no lleva número
  - titulo: Abrir el formulario       # paso: se numera solo (1, 2, 3...)
    texto: Pulsa **Nueva tarea**.
    nota: Si no ves el botón, recarga la página.   # aviso destacado, opcional
    tiempo: "00:00:04.5"              # atajo de una sola captura (o imagen: ruta.png)
    recorte: [0, 0, 1280, 400]        # [x, y, ancho, alto] en px de la captura original
    anotaciones:
      - {tipo: recuadro, caja: [1040, 24, 200, 56]}
      - {tipo: numero, en: [1030, 20], valor: 1}
  - titulo: Llenar los datos
    capturas:                         # secuencia: varias capturas en orden
      - tiempo: 8
        pie: Formulario vacío
        anotaciones: [...]
      - imagen: capturas_propias/lleno.png   # relativa al archivo de la guía
        pie: Formulario lleno
```

Un paso lleva `tiempo` o `imagen` (atajo) o `capturas` (lista), o nada (paso solo de texto). Las
rutas de `imagen` y `video` son relativas al archivo de la guía.

### 4.5 Anotaciones

Coordenadas en px de la captura ORIGINAL (antes del recorte y de reducirla). Para leerlas con
precisión: `fotograma rejilla captura.png` dibuja una cuadrícula con las coordenadas.

| tipo | campos obligatorios | opcionales | qué dibuja |
|---|---|---|---|
| `recuadro` | `caja: [x, y, w, h]` | `color`, `grosor`, `redondeo` | rectángulo hueco |
| `elipse` | `caja` | `color`, `grosor` | elipse hueca dentro de la caja |
| `flecha` | `desde: [x, y]`, `hasta: [x, y]` | `color`, `grosor` | línea con punta en `hasta` |
| `linea` | `puntos: [[x, y], ...]` (2 o más) | `color`, `grosor`, `discontinua` | polilínea |
| `numero` | `en: [x, y]`, `valor` | `color`, `tamano` | círculo relleno con el número (centro en `en`) |
| `marcador` | `en: [x, y]` | `color`, `tamano` | punto con anillo, para señalar un clic |
| `texto` | `en: [x, y]`, `texto` | `color`, `fondo`, `tamano` | rótulo con fondo; `en` es la esquina superior izquierda |
| `resaltado` | `caja` | `color` (amarillo) | marcatexto translúcido |
| `foco` | `caja` | `opacidad` (0.55) | oscurece todo menos la caja |
| `difuminar` | `caja` | `bloque` (px) | pixela la caja (datos sensibles) |

Colores: `rojo`, `verde`, `azul`, `amarillo`, `naranja`, `morado`, `blanco`, `negro` o `#RRGGBB`.
Orden de dibujo: primero `difuminar` y `foco`, después el resto en el orden de la lista. El grosor y
el tamaño de letra se dan como si la imagen midiera 1920 px en su lado mayor y escalan con ella (así se ven igual en video vertical).

### 4.6 Documento resuelto (lo que reciben los exportadores)

```python
{
  "titulo": str, "subtitulo": str | None, "autor": str | None, "fecha": str | None,
  "introduccion": str | None,
  "bloques": [
    {"tipo": "seccion", "titulo": str},
    {"tipo": "paso", "numero": int, "titulo": str, "texto": str | None, "nota": str | None,
     "capturas": [{"archivo": Path,          # PNG ya anotado, recortado y reducido
                   "relativa": "capturas/paso-01-1.png",   # relativa a la carpeta de salida
                   "pie": str | None, "tiempo": "00:00:12" | None}]},
  ],
}
```

## 5. API interna (contratos entre módulos)

```python
# util.py
hhmmss(s, separador=".") -> "00:01:05.250";  corto(s) -> "00:01:05";  parse_tiempo(v) -> float
buscar_programa("ffmpeg"|"ffprobe") -> str | None;  requerir_programa(...) -> str  (FotogramaError)
duracion_video(video) -> float;  leer_datos(ruta) -> object;  escribir_json(ruta, datos)

# transcribir.py
transcribir(video, salida, modelo="large-v3-turbo", idioma=None, vocabulario=None,
            hilos=None, lote=4, dispositivo="cpu", tipo_calculo="int8") -> dict  # el JSON de 4.1

# capturas.py
capturar_cambios(video, salida, max_capturas=150, ancho=1920, desde=None, hasta=None,
                 escena=None) -> Path   # carpeta crv*/ escrita

# cuadros.py
extraer_cuadro(video, segundo, destino) -> Path
extraer_momentos(video, momentos, salida, tope=150) -> list[dict]  # escribe momentos/momentos.json
leer_momentos(ruta_archivo) -> list[dict]     # normaliza el archivo de entrada de 4.3

# indice.py
generar_indice(salida, minutos_tramo=5, hueco=15, por_hoja=12) -> dict  # {"capturas": n, "tramos": n, "hojas": n}

# anotar.py
COLORES: dict[str, tuple[int, int, int]]
validar_anotaciones(anotaciones, ancho=None, alto=None) -> list[str]   # errores legibles
anotar(imagen, anotaciones, estilo=None) -> Image       # copia RGB, coords originales
recortar(imagen, recorte) -> Image
reducir(imagen, ancho_max) -> Image
renderizar(imagen, anotaciones=None, recorte=None, estilo=None, ancho_max=None) -> Image
rejilla(imagen, paso=100) -> Image

# guia.py
cargar_guia(ruta) -> dict          # normalizado: cada paso con lista "capturas"
validar_guia(guia, base) -> list[str]
construir_guia(ruta, salida=None, formatos=("md", "html", "docx")) -> dict[str, Path]

# exportar/markdown.py, html.py, docx.py
exportar(doc, salida: Path) -> Path      # doc = 4.6
```

## 6. Trampas medidas (de la herramienta de la que sale esta)

- crv con `--dedup-window 1`: con la ventana por defecto (4) descarta VOLVER a una pantalla ya
  vista, y en un flujo paso a paso volver es un paso.
- `--frame-width 1920`: en una pantalla compartida dentro de una videollamada, a 1280 el texto
  pequeño (celdas, formularios) no se lee.
- `CRV_NO_MEMORY=1`: crv guarda por defecto un índice de todo lo que ve en `~/.crv/memory.db`.
- crv deja una copia del video en `source.mp4` dentro de su carpeta: se borra.
- faster-whisper con lote 8 revienta la pila en Windows (`0xC00000FD`); 4 va bien y es el defecto.
- faster-whisper 1.2.1 abre los archivos con PyAV y PyAV 19 ya no acepta un parámetro que le pasa:
  el audio lo decodifica ffmpeg a 16 kHz mono y se le pasa el array.
- En Git Bash de Windows, los procesos lanzados en segundo plano murieron sin salida: correr en
  primer plano (con un timeout amplio) o desde PowerShell.
- ffmpeg instalado con winget no entra al PATH hasta abrir otra terminal: `util.buscar_programa`
  lo busca también en la carpeta de winget.
- Más de 999 capturas: ver 4.2.

## 7. Decisiones

- **crv como motor de capturas por cambio de pantalla** (MIT, ya calibrado). Si falta, el resto
  funciona: `capturar` saca cuadros exactos con ffmpeg.
- **Tope de 150 capturas por defecto** en `preparar`, `capturas` y `capturar`, configurable. El flujo
  recomendado es transcribir primero y capturar solo los tramos o momentos que importan.
- **Idioma automático** por defecto; `--idioma es` lo fija y `--vocabulario` da contexto a whisper.
- **Coordenadas en px de la captura original** más el comando `rejilla` para leerlas.
- **HTML autocontenido**: un solo archivo con las imágenes en base64, se manda por correo o chat.
