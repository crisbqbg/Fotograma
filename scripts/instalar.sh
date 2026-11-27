#!/usr/bin/env bash
# Instala fotograma en un entorno virtual (.venv) en la raiz del repositorio.
# Busca Python 3.10 o mayor, crea .venv si no existe, actualiza pip, instala fotograma con el
# extra "video" (transcripcion y capturas) y "dev" (pruebas), revisa ffmpeg y corre
# "fotograma doctor". No instala ffmpeg por su cuenta: solo dice como hacerlo.
#
# Uso: scripts/instalar.sh [--sin-video]
set -euo pipefail

SIN_VIDEO=0
for arg in "$@"; do
    case "$arg" in
        --sin-video) SIN_VIDEO=1 ;;
        -h|--help)
            echo "Uso: $0 [--sin-video]"
            echo "  --sin-video  instala solo '.[dev]' (sin faster-whisper ni claude-real-video)"
            exit 0
            ;;
        *) echo "Opcion desconocida: $arg" >&2; exit 2 ;;
    esac
done

# La raiz es la carpeta padre de este script, se llame desde donde se llame.
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$RAIZ/.venv"
PYTHON_VENV="$VENV/bin/python"

es_python_valido() {
    "$1" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null
}

PYTHON=""
if command -v python3 >/dev/null 2>&1 && es_python_valido python3; then
    PYTHON="python3"
fi
if [ -z "$PYTHON" ] && [ ! -x "$PYTHON_VENV" ]; then
    echo "[FALTA] No encuentro Python 3.10 o mayor."
    case "$(uname -s)" in
        Darwin) echo "        Instalalo con: brew install python" ;;
        *)      echo "        Instalalo con: sudo apt install python3 python3-venv python3-pip" ;;
    esac
    exit 1
fi

if [ -x "$PYTHON_VENV" ]; then
    echo "[ OK ] Se reutiliza el entorno virtual existente: $VENV"
else
    echo "Creando el entorno virtual en $VENV ..."
    "$PYTHON" -m venv "$VENV" || {
        echo "[FALTA] No se pudo crear el entorno virtual."
        echo "        En Debian/Ubuntu: sudo apt install python3-venv"
        exit 1
    }
fi

echo "Actualizando pip ..."
"$PYTHON_VENV" -m pip install --upgrade pip

if [ "$SIN_VIDEO" -eq 1 ]; then
    EXTRAS=".[dev]"
else
    EXTRAS=".[video,dev]"
fi
echo "Instalando fotograma ($EXTRAS) ..."
(cd "$RAIZ" && "$PYTHON_VENV" -m pip install -e "$EXTRAS")

# ffmpeg: solo se avisa, no se instala solo.
if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
    echo "[ OK ] ffmpeg encontrado."
else
    echo "[AVISO] No encuentro ffmpeg/ffprobe. Instalalo con:"
    case "$(uname -s)" in
        Darwin) echo "        brew install ffmpeg" ;;
        *)      echo "        sudo apt install ffmpeg" ;;
    esac
fi

echo
echo "Comprobando la instalacion ..."
CODIGO=0
(cd "$RAIZ" && "$PYTHON_VENV" -m fotograma doctor) || CODIGO=$?

echo
echo "Para usar fotograma en esta terminal: source $VENV/bin/activate"
exit "$CODIGO"
