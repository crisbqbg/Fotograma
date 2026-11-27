"""Cuadros exactos con ffmpeg (momentos).

Nombre de los archivos de momentos: momento_<milisegundos, 8 digitos>.png, p. ej. el segundo 12.5
es momento_00012500.png. Asi el orden alfabetico es el orden de tiempo, el nombre no depende de
cuantos momentos haya y se pueden anadir momentos en otra corrida sin renumerar nada.

-ss va antes de -i (busqueda rapida; con -frames:v 1 sigue siendo exacto al cuadro). El PNG sale a
la resolucion nativa del video.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .util import (FotogramaError, duracion_video, escribir_json, hhmmss, leer_datos, parse_tiempo,
                   requerir_programa)


def _intento(ffmpeg: str, video, segundo: float, destino: Path):
    destino.unlink(missing_ok=True)
    r = subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-y", "-ss", f"{segundo:.3f}", "-i", str(video),
         "-frames:v", "1", str(destino)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return r, r.returncode == 0 and destino.is_file()


def _ejecutar(ffmpeg: str, video, segundo: float, destino: Path, duracion: float | None = None) -> None:
    """Saca un cuadro. Cerca del final (menos de 1 s) -ss puede pasarse del ultimo cuadro y ffmpeg
    no escribe nada: se retrocede de 0,1 s en 0,1 s hasta dar con el ultimo cuadro disponible."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    r, ok = _intento(ffmpeg, video, segundo, destino)
    if ok:
        return
    cerca_del_final = duracion is not None and duracion - segundo < 1.0
    if cerca_del_final:
        for paso in range(1, 11):
            atras = segundo - 0.1 * paso
            if atras < 0:
                break
            r, ok = _intento(ffmpeg, video, atras, destino)
            if ok:
                return
    cola = (r.stderr or "").strip()[-300:]
    if cerca_del_final:
        raise FotogramaError(
            f"ffmpeg no pudo sacar el cuadro del segundo {segundo:g}, cerca del final del video "
            f"(duracion {duracion:.2f} s): {cola}"
        )
    raise FotogramaError(f"ffmpeg no pudo sacar el cuadro del segundo {segundo:g}: {cola}")


def _validar_segundo(segundo: float, duracion: float) -> None:
    if segundo < 0:
        raise FotogramaError(f"Segundo negativo: {segundo}")
    if segundo > duracion:
        raise FotogramaError(
            f"El segundo {segundo:g} pasa de la duracion del video ({duracion:.2f} s)"
        )


def extraer_cuadro(video, segundo: float, destino) -> Path:
    """Saca un cuadro PNG del video en `segundo` y lo guarda en `destino`."""
    ffmpeg = requerir_programa("ffmpeg")
    if not Path(video).is_file():
        raise FotogramaError(f"No existe el video {video}")
    duracion = duracion_video(video)
    _validar_segundo(float(segundo), duracion)
    destino = Path(destino)
    _ejecutar(ffmpeg, video, float(segundo), destino, duracion)
    return destino


def leer_momentos(ruta) -> list[dict]:
    """Normaliza el archivo de entrada de 4.3 a [{"segundo": float, "motivo": str | None}]."""
    datos = leer_datos(ruta)
    if isinstance(datos, dict):
        if "momentos" not in datos:
            raise FotogramaError(f"{ruta}: falta la clave 'momentos'")
        datos = datos["momentos"]
    if not isinstance(datos, list):
        raise FotogramaError(f"{ruta}: se esperaba una lista de segundos u objetos con tiempo y motivo")
    salida = []
    for i, it in enumerate(datos, 1):
        if isinstance(it, dict):
            valor = it.get("tiempo", it.get("segundo"))
            if valor is None:
                raise FotogramaError(f"{ruta}: el momento {i} no tiene 'tiempo'")
            motivo = it.get("motivo")
            motivo = None if motivo is None else str(motivo)
        elif isinstance(it, (int, float, str)) and not isinstance(it, bool):
            valor, motivo = it, None
        else:
            raise FotogramaError(f"{ruta}: momento {i} no valido: {it!r}")
        salida.append({"segundo": parse_tiempo(valor), "motivo": motivo})
    return salida


def _normalizar(momentos) -> list[dict]:
    """Acepta segundos sueltos o dicts {segundo, motivo}; ordena y quita duplicados exactos."""
    vistos: dict[int, dict] = {}
    for m in momentos:
        if isinstance(m, dict):
            seg, motivo = parse_tiempo(m["segundo"]), m.get("motivo")
        else:
            seg, motivo = parse_tiempo(m), None
        clave = int(round(seg * 1000))
        if clave in vistos:
            if vistos[clave]["motivo"] is None and motivo is not None:
                vistos[clave]["motivo"] = motivo
        else:
            vistos[clave] = {"segundo": seg, "motivo": motivo}
    return [vistos[k] for k in sorted(vistos)]


def _archivo(segundo: float) -> str:
    return f"momento_{int(round(segundo * 1000)):08d}.png"


def extraer_momentos(video, momentos, salida, tope: int = 150) -> list[dict]:
    """Saca un PNG por momento en salida/momentos/ y fusiona salida/momentos/momentos.json.

    `momentos`: lista de segundos o de dicts {segundo, motivo} (lo que da leer_momentos). Los que ya
    estaban extraidos no se repiten. Devuelve la lista completa (previos y nuevos) ordenada por tiempo.
    """
    ffmpeg = requerir_programa("ffmpeg")
    video = Path(video)
    if not video.is_file():
        raise FotogramaError(f"No existe el video {video}")
    nuevos = _normalizar(momentos)
    if len(nuevos) > tope:
        raise FotogramaError(
            f"Hay {len(nuevos)} momentos y el tope es {tope}. Sube el tope con --tope {len(nuevos)} "
            "o reduce la lista."
        )
    carpeta = Path(salida) / "momentos"
    indice = carpeta / "momentos.json"
    previos: dict[int, dict] = {}
    if indice.is_file():
        datos = leer_datos(indice)
        for m in (datos.get("momentos", []) if isinstance(datos, dict) else []):
            previos[int(round(float(m["segundo"]) * 1000))] = m

    duracion = duracion_video(video)
    for m in nuevos:
        _validar_segundo(m["segundo"], duracion)
    for m in nuevos:
        clave = int(round(m["segundo"] * 1000))
        archivo = _archivo(m["segundo"])
        if clave in previos and (carpeta / previos[clave]["archivo"]).is_file():
            if previos[clave].get("motivo") is None and m["motivo"] is not None:
                previos[clave]["motivo"] = m["motivo"]
            continue
        _ejecutar(ffmpeg, video, m["segundo"], carpeta / archivo, duracion)
        previos[clave] = {"archivo": archivo, "segundo": round(m["segundo"], 3),
                          "tiempo": hhmmss(m["segundo"]), "motivo": m["motivo"]}
    todos = [previos[k] for k in sorted(previos)]
    escribir_json(indice, {"video": video.name, "momentos": todos})
    return todos
