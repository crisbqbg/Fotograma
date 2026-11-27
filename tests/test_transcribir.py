from fotograma.transcribir import escribir_salidas, formato_srt, formato_txt

SEGS = [{"inicio": 0.0, "fin": 2.1, "texto": "Hola", "palabras": []},
        {"inicio": 3661.5, "fin": 3663.0, "texto": "Adios", "palabras": []}]


def test_formatos():
    assert formato_txt(SEGS) == "[00:00:00] Hola\n[01:01:01] Adios\n"
    srt = formato_srt(SEGS)
    assert srt.startswith("1\n00:00:00,000 --> 00:00:02,100\nHola\n\n2\n01:01:01,500 --> 01:01:03,000\nAdios")


def test_escribir_salidas(tmp_path):
    escribir_salidas(tmp_path, {"video": "a.mp4", "segmentos": SEGS})
    for n in ("transcripcion.json", "transcripcion.srt", "transcripcion.txt"):
        assert (tmp_path / n).is_file()
