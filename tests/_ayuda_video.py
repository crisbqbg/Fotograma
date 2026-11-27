"""Genera un video lavfi de 4 s (testsrc2 + audio silencioso) para los tests lentos."""
from __future__ import annotations

import subprocess

from fotograma.util import buscar_programa


def hacer_video(destino, segundos: int = 4):
    ffmpeg = buscar_programa("ffmpeg")
    cmd = [ffmpeg, "-nostdin", "-v", "error", "-y",
           "-f", "lavfi", "-i", f"testsrc2=size=320x240:rate=10:duration={segundos}",
           "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono",
           "-t", str(segundos), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(destino)]
    subprocess.run(cmd, check=True, capture_output=True)
    return destino
