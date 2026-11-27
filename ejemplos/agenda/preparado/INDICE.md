# Indice: demo.mp4

- Duracion: 00:00:27
- Capturas: 5 (cambio de pantalla en `crv*/frames/` y cuadros exactos en `momentos/`)
- Transcripcion: `transcripcion.txt` / `.json` / `.srt` (faster-whisper large-v3-turbo, local)
- Hojas de contacto: 1 en `hojas/`, 12 capturas cada una
- `HUECO`: mas de 15 s sin captura; si lo dicho ahi importa, sacar el cuadro con `fotograma capturar`.
- Las palabras entre corchetes tienen confianza baja (< 0.5) en la transcripcion.

| Tramo | Desde | Hasta | Capturas | Palabras | Empieza con... | Detalle |
|---|---|---|---|---|---|---|
| 1 | 00:00:00 | 00:00:15 | 3 | 34 | Esta es la agenda de tareas. Para crear una tarea, pulsa el | [tramos/tramo_01.md](tramos/tramo_01.md) |
| 2 | 00:00:15 | 00:00:27 | 2 | 23 | o Baja. Con los datos completos, pulsa el botón Guardar. Listo. Aparece | [tramos/tramo_02.md](tramos/tramo_02.md) |

Con videos largos se analiza un tramo por subagente: cada `tramos/tramo_NN.md` es independiente y la numeracion de capturas (#) es global.
