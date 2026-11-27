# fotograma: guía para Claude

Herramienta local para convertir un video (grabación de pantalla, reunión, demo) en una **guía o
informe**: pasos numerados, secuencias de capturas recortadas y **anotadas** (recuadros, flechas,
líneas, números de paso, resaltados, foco, difuminado) y exportación a Markdown, HTML autocontenido
y Word. Es agnóstica al proyecto y al video. Todo corre en local; nada se sube.

**Para hacer una guía o un informe de un video, sigue la skill `fotograma`**
(`.claude/skills/fotograma/SKILL.md`): tiene el flujo completo paso a paso.

## 1. Estado de la instalación (lo primero en una sesión nueva)

```bash
# Windows (Git Bash o PowerShell)
.venv/Scripts/python -m fotograma doctor
# macOS / Linux
.venv/bin/python -m fotograma doctor
```

Si no existe `.venv`, instalar (crea el entorno, instala dependencias, comprueba ffmpeg y corre
`doctor`):

```bash
powershell -ExecutionPolicy Bypass -File scripts/instalar.ps1   # Windows
bash scripts/instalar.sh                                         # macOS / Linux
```

ffmpeg no lo instala el script (necesita permisos del sistema): si `doctor` dice que falta, dile a la
persona el comando que muestra (`winget install Gyan.FFmpeg`, `brew install ffmpeg`,
`sudo apt install ffmpeg`). El modelo de whisper (unos 1,6 GB) se descarga solo la primera vez que
se transcribe.

En adelante, `fotograma` significa `.venv/Scripts/python -m fotograma` (Windows) o
`.venv/bin/python -m fotograma` (macOS/Linux).

## 2. Comandos

| Comando | Qué hace |
|---|---|
| `fotograma doctor` | Comprueba Python, entorno, ffmpeg, dependencias, crv, modelo y disco |
| `fotograma preparar VIDEO DIR --solo-transcripcion` | Transcribe y escribe `DIR/INDICE.md` por tramos. Primer paso recomendado |
| `fotograma preparar VIDEO DIR` | Transcripción + capturas por cambio de pantalla (tope 150) + índice |
| `fotograma capturas VIDEO DIR --desde 1:30 --hasta 5:00` | Capturas por cambio de pantalla solo de esa ventana (`DIR/crv_000130-000500/`) |
| `fotograma capturar VIDEO DIR --en 95.5 --en 2:10 [--motivo ...]` | Cuadros exactos a resolución nativa en `DIR/momentos/` (o `--momentos archivo.yaml`) |
| `fotograma indice DIR` | Rehace `INDICE.md`, `tramos/` y `hojas/` |
| `fotograma rejilla IMG [--paso 50]` | Copia de la captura con cuadrícula y coordenadas, para leer posiciones |
| `fotograma anotar IMG anot.yaml` | Vista previa de una captura anotada (`IMG.anotada.png`) |
| `fotograma guia guia.yaml [--validar] [--formatos md,html,docx] [-o DIR]` | Valida o arma la guía |
| `fotograma ejemplo DIR [--narrar] [--sin-preparar]` | Video sintético de ejemplo, preparado y guía |

Formatos (guía, anotaciones, índice, momentos): `docs/diseno.md` sección 4. El ejemplo completo y
real está en `ejemplos/agenda/` (`guia.yaml` y lo que genera en `salida/`). Su video no se versiona:
para volver a armar esa guía, primero `fotograma ejemplo ejemplos/agenda` (regenera `demo.mp4`).

## 3. Dónde van las cosas

- Los videos y su trabajo van en `trabajo/<nombre>/` (está en `.gitignore`) o fuera del repo. Nunca
  se versiona un video, una captura o una transcripción de un caso real.
- La guía de cada video: `trabajo/<nombre>/guia.yaml`; sale en `trabajo/<nombre>/salida/`.
- `ejemplos/` solo lleva material sintético generado por `fotograma ejemplo`.

## 4. Trampas medidas

- **Procesos largos**: transcribir 21 min de video tarda unos 9 min en CPU (large-v3-turbo int8).
  Córrelo en primer plano con un timeout amplio (600000 ms). Si puede pasar de 10 min (videos de
  más de unos 25 min), lánzalo en segundo plano desde PowerShell y espera el aviso, o pide a la
  persona que lo corra con `! <comando>`. En Git Bash de Windows los procesos en segundo plano
  murieron sin salida: ahí no.
- **Coordenadas**: `tiempo` en la guía saca el cuadro a resolución NATIVA del video; crv reduce sus
  capturas a `--ancho` (1920) si el video es más ancho (nunca las agranda). Las coordenadas de las
  anotaciones se leen siempre sobre la misma imagen que usa la guía: o `capturar --en` (nativa, igual
  que `tiempo`) o `imagen:` apuntando al archivo de crv. `rejilla` imprime el tamaño en px. Si
  `fotograma guia` da AVISO de anotación fuera de la imagen o del recorte, casi siempre es eso.
- **Imágenes reducidas al leerlas**: Claude ve las capturas grandes reducidas; no estimes píxeles a
  ojo, lee los rótulos de `rejilla`.
- crv con `--dedup-window 1` (ya fijado): con la ventana por defecto descarta volver a una pantalla
  ya vista, y volver es un paso.
- `--lote 4` en faster-whisper (ya fijado): con 8 revienta la pila en Windows (`0xC00000FD`).
- El audio lo decodifica ffmpeg, no PyAV (faster-whisper 1.2.1 y PyAV 19 no se entienden).
- ffmpeg recién instalado con winget no entra al PATH hasta abrir otra terminal; `doctor` y la
  herramienta lo encuentran igual en la carpeta de winget.
- Con más de 999 capturas crv escribe `frames.json` en orden de nombre; el índice ordena por tiempo.
- La transcripción puede juntar frases en un segmento largo; el índice reparte lo dicho por
  PALABRA entre capturas, así que eso no afecta.

## 5. Desarrollo

- Código en `src/fotograma/`; diseño, contratos entre módulos y decisiones en `docs/diseno.md`.
- Pruebas: `.venv/Scripts/python -m pytest -q` (macOS/Linux: `.venv/bin/python -m pytest -q`). Las
  marcadas `lento` necesitan ffmpeg y algunas crv; se saltan solas si falta. Solo las rápidas:
  `-m "not lento"`. Antes de dar algo por hecho, pruebas en verde.
- Regenerar el ejemplo tras tocar anotación o exportadores:
  `fotograma ejemplo ejemplos/agenda --narrar` (el video no se versiona; revisar el diff de
  `ejemplos/`, y que no queden rutas personales en los JSON).
- Commits con Conventional Commits y su porqué en el cuerpo. Textos: solo ASCII y acentos del
  español; sin emojis ni em dash en la documentación.
- Sin datos reales en el repo: ni videos, ni capturas, ni transcripciones, ni nombres de personas o
  empresas, ni rutas personales. Ejemplos inventados.
- Licencias de dependencias: `docs/licencias.md` (todo compatible con MIT).
