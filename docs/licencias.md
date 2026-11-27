# Licencias de terceros

fotograma se publica con licencia MIT (`LICENSE`). No incluye código ni binarios de terceros: las
dependencias se instalan con pip desde PyPI y ffmpeg lo instala cada persona. Revisado el
2026-11-26 con las versiones instaladas en el entorno de desarrollo.

| Componente | Para qué | Licencia |
|---|---|---|
| Pillow | dibujar anotaciones, hojas de contacto, video sintético | MIT-CMU (tipo MIT) |
| PyYAML | leer guías y momentos en YAML | MIT |
| python-docx (y lxml) | exportar a Word | MIT (lxml: BSD-3-Clause) |
| claude-real-video (crv) | capturas por cambio de pantalla | MIT |
| faster-whisper | transcripción local | MIT |
| CTranslate2 | motor de inferencia de faster-whisper | MIT |
| onnxruntime | detector de voz (VAD) de faster-whisper | MIT |
| PyAV (av) | dependencia de faster-whisper (fotograma no la usa para leer) | BSD-3-Clause |
| huggingface_hub, tokenizers | descarga del modelo y tokenizador | Apache-2.0 |
| numpy | audio en memoria | BSD-3-Clause |
| yt-dlp | dependencia de crv (fotograma solo trabaja con archivos locales) | Unlicense |
| Modelo Whisper large-v3-turbo (pesos convertidos por mobiuslabsgmbh) | transcripción | MIT (pesos originales de OpenAI) |
| ffmpeg / ffprobe | decodificar video y audio; programa externo, no se redistribuye | LGPL-2.1+ o GPL según la compilación |

Todas son compatibles con publicar fotograma como MIT. Si algún día se empaqueta ffmpeg junto con la
herramienta, hay que revisar la licencia de esa compilación (las "full" de Windows son GPL).
