#!/usr/bin/env bash
# Crea .venv (si no existe) e instala dependencias + navegador de Playwright.
# Uso: ./setup.sh            (solo dependencias)
#      ./setup.sh --browser  (además descarga chromium para Playwright)
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if [ ! -x ".venv/bin/python" ]; then
    echo "Creando .venv..."
    "$PYTHON" -m venv .venv || {
        echo "No se pudo crear el entorno virtual (¿Python 3.11+ instalado? En Debian/Ubuntu: apt install python3-venv)" >&2
        exit 1
    }
else
    echo ".venv ya existe, se reutiliza."
fi

PY=".venv/bin/python"
"$PY" -m pip install --upgrade pip
"$PY" -m pip install -e ".[dev]"

if [ "${1:-}" = "--browser" ]; then
    "$PY" -m playwright install --with-deps chromium
fi

if [ ! -f .env ] && [ -f .env.example ]; then
    cp .env.example .env
    echo "Creado .env desde .env.example: rellena HOYMILES_USER y HOYMILES_PASSWORD."
fi

echo "Listo. Activa el entorno con: source .venv/bin/activate"
