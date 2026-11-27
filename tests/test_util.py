import pytest

from fotograma.util import FotogramaError, corto, hhmmss, parse_tiempo


@pytest.mark.parametrize("valor,esperado", [
    (90, 90.0), (90.5, 90.5), ("90", 90.0), ("1:30", 90.0), ("01:30.5", 90.5),
    ("00:01:30.5", 90.5), ("00:01:30,5", 90.5), (" 2:00 ", 120.0), ("1:00:00", 3600.0), (0, 0.0),
])
def test_parse_tiempo_formas(valor, esperado):
    assert parse_tiempo(valor) == pytest.approx(esperado)


@pytest.mark.parametrize("valor", [-1, -0.5, "", "  ", "abc", "1:2:3:4", "1:xx", "-5"])
def test_parse_tiempo_errores(valor):
    with pytest.raises(FotogramaError):
        parse_tiempo(valor)


def test_hhmmss():
    assert hhmmss(65.25) == "00:01:05.250"
    assert hhmmss(65.25, ",") == "00:01:05,250"
    assert hhmmss(3661.5) == "01:01:01.500"
    assert hhmmss(-3) == "00:00:00.000"
    assert hhmmss(0.9996) == "00:00:01.000"


def test_corto():
    assert corto(65.9) == "00:01:05"
    assert corto(0) == "00:00:00"
    assert corto(7322) == "02:02:02"
