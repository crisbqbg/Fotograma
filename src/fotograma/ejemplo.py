"""Ejemplo de punta a punta sin datos reales: video sintetico, preparado y guia anotada.

Sirve de demostracion (ejemplos/agenda/ en el repo) y de prueba e2e. La guia esta escrita a mano
como la escribiria el modelo tras leer el indice; las coordenadas son las de pantallas.json (las
cajas reales de lo que dibuja sintetico.py). Los tiempos se calculan al vuelo porque con narracion
cada pantalla dura lo que dura su frase.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from string import Template

from fotograma.util import FotogramaError, buscar_programa

GUIA = Template("""\
# Guía de ejemplo de fotograma. Las coordenadas son px de la captura original (1280x720).
titulo: Cómo crear una tarea en la Agenda de tareas
subtitulo: Guía de ejemplo generada con fotograma a partir de un video sintético
autor: fotograma
introduccion: |
  Esta guía muestra cómo dar de alta una tarea en **Agenda de tareas**, una aplicación inventada
  para el ejemplo. Cada paso lleva la captura del video con lo que hay que mirar señalado.

  - Duración del video: unos 20 segundos (algo más si va narrado).
  - No hace falta ningún permiso especial.
video: demo.mp4
estilo:
  color: rojo
  grosor: 9
  ancho_max: 1280
pasos:
  - seccion: Abrir el formulario
  - titulo: Pulsar Nueva tarea
    texto: En la pantalla principal, pulsa el botón **Nueva tarea**, arriba a la derecha.
    tiempo: "$lista"
    recorte: [560, 0, 720, 420]
    anotaciones:
      - {tipo: foco, caja: [1050, 4, 200, 56]}
      - {tipo: recuadro, caja: [1054, 6, 192, 52], redondeo: 10}
      - {tipo: flecha, desde: [860, 220], hasta: [1048, 50]}
      - {tipo: texto, en: [640, 228], texto: "Haz clic aquí"}
      - {tipo: numero, en: [1030, 32], valor: 1}

  - seccion: Llenar los datos
  - titulo: Completar los campos
    texto: |
      Se abre un formulario con tres campos. Llénalos en este orden:

      1. **Título**: qué hay que hacer.
      2. **Fecha**: cuándo vence, en formato `dd/mm/aaaa`.
      3. **Prioridad**: alta, media o baja.
    tiempo: "$formulario_vacio"
    recorte: [320, 90, 640, 620]
    anotaciones:
      - {tipo: recuadro, caja: [376, 206, 528, 56], color: azul}
      - {tipo: recuadro, caja: [376, 306, 528, 56], color: azul}
      - {tipo: recuadro, caja: [376, 406, 528, 56], color: azul}
      - {tipo: numero, en: [356, 234], valor: 1, color: azul}
      - {tipo: numero, en: [356, 334], valor: 2, color: azul}
      - {tipo: numero, en: [356, 434], valor: 3, color: azul}
  - titulo: Elegir la prioridad
    texto: Abre la lista de **Prioridad** y elige una opción. La selección queda escrita en el campo.
    nota: Si la tarea vence hoy, elige siempre **alta**.
    capturas:
      - tiempo: "$prioridad_abierta"
        pie: La lista abierta, con la opción alta resaltada
        recorte: [320, 380, 640, 220]
        anotaciones:
          - {tipo: resaltado, caja: [382, 464, 516, 36]}
          - {tipo: marcador, en: [420, 482]}
      - tiempo: "$formulario_lleno"
        pie: La prioridad elegida queda en el campo
        recorte: [320, 380, 640, 220]
        anotaciones:
          - {tipo: recuadro, caja: [376, 406, 528, 56], color: verde}

  - seccion: Guardar y comprobar
  - titulo: Guardar la tarea
    texto: Revisa los datos y pulsa **Guardar**. Con **Cancelar** se cierra el formulario sin guardar.
    nota: En esta captura se difumina la fecha para mostrar cómo ocultar datos sensibles en una guía.
    tiempo: "$formulario_lleno"
    recorte: [320, 90, 640, 620]
    anotaciones:
      - {tipo: difuminar, caja: [380, 310, 520, 48]}
      - {tipo: recuadro, caja: [376, 606, 158, 56], color: rojo}
      - {tipo: linea, puntos: [[720, 560], [720, 590], [534, 634]], discontinua: true, color: naranja}
      - {tipo: texto, en: [600, 520], texto: "Guardar", color: naranja}
      - {tipo: numero, en: [356, 634], valor: 4}
  - titulo: Comprobar que se guardó
    texto: Arriba aparece el aviso **Tarea guardada** y la tarea nueva queda la primera de la lista.
    tiempo: "$confirmacion"
    anotaciones:
      - {tipo: recuadro, caja: [436, 72, 408, 60], color: verde, redondeo: 12}
      - {tipo: resaltado, caja: [40, 150, 1200, 64], color: verde}
      - {tipo: elipse, caja: [20, 140, 330, 84], color: verde}
      - {tipo: flecha, desde: [640, 136], hasta: [360, 176], color: verde}
""")


def escribir_guia(carpeta: Path, pantallas: dict) -> Path:
    """guia.yaml del ejemplo con el segundo central de cada pantalla."""
    tiempos = {p["nombre"]: f"{(p['desde'] + p['hasta']) / 2:.2f}" for p in pantallas["pantallas"]}
    destino = carpeta / "guia.yaml"
    destino.write_text(GUIA.substitute(tiempos), encoding="utf-8", newline="\n")
    return destino


def crear_ejemplo(carpeta: str | Path, narrar: bool = False, preparar: bool = True,
                  modelo: str = "large-v3-turbo") -> dict[str, Path]:
    """Genera demo.mp4, lo prepara (si estan crv y faster-whisper) y arma la guia de ejemplo.

    La transcripcion solo corre si el video salio narrado: sin voz no hay nada que transcribir.
    """
    from fotograma.guia import construir_guia
    from fotograma.sintetico import generar_video

    if not buscar_programa("ffmpeg"):
        raise FotogramaError("El ejemplo necesita ffmpeg: corre 'fotograma doctor'.")
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    pantallas = generar_video(carpeta, narrar=narrar)
    video = carpeta / pantallas["video"]
    hechos: dict[str, Path] = {"video": video, "pantallas": carpeta / "pantallas.json"}

    if preparar:
        preparado = carpeta / "preparado"
        algo = False
        if pantallas.get("narrado") and importlib.util.find_spec("faster_whisper"):
            from fotograma.transcribir import transcribir

            transcribir(video, preparado, modelo=modelo, idioma="es",
                        vocabulario="Agenda de tareas, Nueva tarea, Prioridad, Guardar.")
            algo = True
        if importlib.util.find_spec("claude_real_video"):
            from fotograma.capturas import capturar_cambios

            capturar_cambios(video, preparado, max_capturas=20, ancho=1280)
            algo = True
        if algo:
            from fotograma.indice import generar_indice

            generar_indice(preparado, minutos_tramo=0.25)
            hechos["indice"] = preparado / "INDICE.md"
        else:
            print("Sin crv ni faster-whisper: se salta el preparado (pip install -e \".[video]\").")

    hechos["guia"] = escribir_guia(carpeta, pantallas)
    hechos.update(construir_guia(hechos["guia"], carpeta / "salida"))
    return hechos
