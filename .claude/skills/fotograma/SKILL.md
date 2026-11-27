---
name: fotograma
description: Convierte un video (grabación de pantalla, reunión, demo) en una guía paso a paso o un informe con capturas recortadas y anotadas (recuadros, flechas, líneas, números de paso, resaltados, difuminado), exportado a Markdown, HTML autocontenido y Word. Úsala cuando pidan analizar un video, documentar un proceso grabado, hacer un manual, una guía o un informe a partir de un video, o sacar y señalar capturas de un video.
---

# Hacer una guía o un informe a partir de un video

`fotograma` = `.venv/Scripts/python -m fotograma` (Windows) o `.venv/bin/python -m fotograma`
(macOS/Linux), desde la raíz de este repo. Detalle de formatos: `docs/diseno.md` sección 4. Ejemplo
real completo: `ejemplos/agenda/guia.yaml` y su `salida/`.

## 0. Antes de empezar

1. `fotograma doctor`. Si falta algo, arréglalo o dile a la persona el comando (ver `CLAUDE.md` 1).
2. Aclara con la persona, si no lo dijo: qué video (ruta), **qué quiere** (guía paso a paso para
   alguien que repite el proceso, o informe de lo que pasa en el video), para quién, en qué idioma,
   si interesa todo el video o un tramo, y si hay datos sensibles que ocultar. Pregunta con opciones
   concretas; no lo supongas.
3. Carpeta de trabajo: `trabajo/<nombre-corto>/` (está en `.gitignore`). Nunca versiones nada de un
   video real.

## 1. Transcribir primero

```bash
fotograma preparar "<video>" trabajo/<nombre> --solo-transcripcion --idioma es \
  --vocabulario "nombres propios, productos y jerga que se oyen en el video"
```

- En primer plano y con timeout de 600000 ms. Unos 0,4 min por minuto de video en CPU. Si el video
  pasa de unos 25 min, ver `CLAUDE.md` 4 (procesos largos).
- Sin `--idioma` lo detecta; el `--vocabulario` mejora mucho cómo se escriben los nombres.
- Deja `transcripcion.txt` (una línea por segmento con `[hh:mm:ss]`), `INDICE.md` y `tramos/`.

## 2. Leer y elegir los momentos

- Lee `INDICE.md` y `transcripcion.txt`. Arma una lista de momentos: segundo, qué pasa, por qué
  importa (cada acción, pantalla nueva, decisión, error, resultado).
- **Videos largos (varios tramos): un subagente por tramo.** A cada uno dale la ruta de su
  `tramos/tramo_NN.md`, el objetivo de la guía y pídele que devuelva solo la lista de momentos
  (segundo, qué pasa, paso propuesto). Lanza los subagentes en paralelo y une sus listas.
- Si la transcripción no basta para ubicar algo (pantalla sin narración), saca capturas del tramo
  (paso 3) y mira la hoja de contacto.

## 3. Sacar solo las capturas que importan

Tope por defecto: 150 capturas por llamada (`--max-capturas` / `--tope`).

- Cuadros exactos de los momentos elegidos (lo normal para una guía):
  ```bash
  fotograma capturar "<video>" trabajo/<nombre> --en 95.5 --en 2:10 --motivo "pulsa Guardar"
  # o muchos a la vez: --momentos trabajo/<nombre>/momentos.yaml
  #   (lista de {tiempo: "00:01:35.5", motivo: "..."})
  ```
- Capturas por cambio de pantalla de una ventana (para ver qué pasa en un tramo sin narrar):
  ```bash
  fotograma capturas "<video>" trabajo/<nombre> --desde 1:30 --hasta 5:00
  ```
- Cada comando rehace el índice. Recorre primero `hojas/` (12 capturas por imagen, con número y
  tiempo) y abre a tamaño completo solo las que vas a usar.
- Si un momento cae en una transición (pantalla a medio cargar), prueba medio segundo después.

## 4. Decidir qué se ve y leer coordenadas

Por captura, decide: qué hay que mirar (un elemento, una zona), qué recorte da contexto suficiente
sin ruido, y qué hay que ocultar.

```bash
fotograma rejilla trabajo/<nombre>/momentos/momento_00095500.png          # cuadrícula cada 100 px
fotograma rejilla trabajo/<nombre>/momentos/momento_00095500.png --paso 50
```

- Lee las coordenadas en los rótulos de la rejilla, no a ojo: las imágenes grandes te llegan
  reducidas. `rejilla` imprime el tamaño real en px.
- **Las coordenadas van en px de la imagen que usa la guía.** `tiempo` en la guía saca el cuadro a
  resolución nativa, igual que `capturar`: lee coordenadas sobre `momentos/`. Las capturas de crv
  tienen la misma resolución salvo en videos de más de 1920 px de ancho (crv las reduce); en ese
  caso úsalas en la guía con `imagen:` y lee sobre ellas.
- Prueba las anotaciones de una captura antes de seguir:
  ```bash
  fotograma anotar <captura.png> anot.yaml      # anot.yaml: lista de anotaciones o {recorte, anotaciones}
  ```
  y abre `<captura>.anotada.png` para comprobar que cada marca cae donde debe.

## 5. Escribir la guía

`trabajo/<nombre>/guia.yaml` (rutas relativas a este archivo):

```yaml
titulo: Cómo <hacer la tarea>
subtitulo: <para quién / versión>
fecha: 2026-11-26
video: '<ruta al video>'           # relativa a este archivo o absoluta; con / o entre comillas simples
                                   # ("C:\Users\..." entre comillas dobles rompe el YAML: \U es un escape)
introduccion: |
  Para qué sirve la guía y qué hace falta antes de empezar.
estilo: {color: rojo, ancho_max: 1600}
pasos:
  - seccion: <Fase del proceso>
  - titulo: <Verbo en imperativo + objeto>
    texto: Qué hacer y qué se espera ver. **Negrita** para los nombres de botones y campos.
    nota: Aviso importante (opcional).
    tiempo: "00:01:35.5"
    recorte: [x, y, ancho, alto]
    anotaciones:
      - {tipo: recuadro, caja: [x, y, w, h]}
      - {tipo: numero, en: [x, y], valor: 1}
  - titulo: Paso con varias capturas (secuencia)
    capturas:
      - {tiempo: "00:02:10", pie: Antes, anotaciones: [...]}
      - {tiempo: "00:02:14", pie: Después}
```

Tipos de anotación (coordenadas en px de la captura original, antes del recorte):

| tipo | campos | usar para |
|---|---|---|
| `recuadro` | `caja: [x,y,w,h]`, `redondeo` | el botón o campo que hay que tocar |
| `elipse` | `caja` | rodear algo irregular |
| `flecha` | `desde: [x,y]`, `hasta: [x,y]` | llevar la vista a algo pequeño o lejos de su rótulo |
| `linea` | `puntos: [[x,y], ...]`, `discontinua` | recorridos, relacionar dos zonas |
| `numero` | `en: [x,y]`, `valor` | orden de acciones dentro de una captura |
| `marcador` | `en: [x,y]` | dónde se hace clic |
| `texto` | `en: [x,y]`, `texto`, `fondo` | rótulo corto ("Haz clic aquí") |
| `resaltado` | `caja` | marcatexto sobre un dato o una fila |
| `foco` | `caja`, `opacidad` | pantallas cargadas: oscurece todo lo demás |
| `difuminar` | `caja`, `bloque` | **datos sensibles**: correos, nombres, documentos, importes, tokens |

Todos aceptan `color` (`rojo`, `verde`, `azul`, `amarillo`, `naranja`, `morado`, `blanco`, `negro`
o `#RRGGBB`), `grosor` donde hay trazo y `tamano` en `numero`, `marcador` y `texto`. Grosor y tamaño
se dan como si la imagen midiera 1920 px en su lado mayor y escalan con ella.

Criterio:
- Un paso, una acción. Título en imperativo. El texto dice qué hacer y qué debe aparecer después.
- Pocas marcas por captura (1 a 3); `numero` solo si hay orden dentro de la captura.
- Recorta a la zona del paso dejando contexto para ubicarse (la barra o el título de la ventana).
- Difumina siempre los datos personales o de clientes que aparezcan, aunque no los pidan.
- **Informe** en vez de guía: mismas piezas; usa `seccion` para Resumen, Hallazgos, Problemas,
  Recomendaciones, y cada hallazgo como un "paso" con su evidencia (captura y minuto).

## 6. Armar y revisar

```bash
fotograma guia trabajo/<nombre>/guia.yaml --validar     # todos los errores a la vez
fotograma guia trabajo/<nombre>/guia.yaml                # md, html y docx en trabajo/<nombre>/salida/
```

- Los `AVISO` de coordenadas fuera de la imagen casi siempre son coordenadas leídas sobre otra
  resolución (ver paso 4).
- **Abre cada `salida/capturas/paso-NN-K.png`** y comprueba que las marcas caen en su sitio y que no
  queda nada sensible a la vista. Corrige y vuelve a armar.
- Entrega a la persona las rutas de `guia.html` (un solo archivo, se manda tal cual), `guia.docx` y
  `guia.md`, y di qué decisiones tomaste (qué tramo, qué se ocultó, qué quedó fuera).
