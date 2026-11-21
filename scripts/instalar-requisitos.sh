#!/usr/bin/env bash
#
# La Huerta · instalación de requisitos
#
# Instala lo mínimo para que la API funcione: el módulo de entornos
# virtuales de Python, la biblioteca del sistema para hablar con
# PostgreSQL (libpq5) y las dependencias de requirements.txt.
#
# Se puede repetir: después de traer una versión nueva (git pull),
# vuelve a lanzarlo para instalar las dependencias que hayan cambiado.
#
# NO instala la base de datos ni configura el servidor web, el servicio
# de systemd o el cortafuegos. Eso es parte de vuestro trabajo.
#
# Uso, desde la carpeta del repositorio:
#   bash scripts/instalar-requisitos.sh

set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API="$RAIZ/api"

echo "==> 1/3 · Instalando python3-venv y libpq5 (te pedirá la contraseña)"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-venv libpq5

echo "==> 2/3 · Creando el entorno virtual en api/.venv (si no existe)"
python3 -m venv "$API/.venv"

echo "==> 3/3 · Instalando las dependencias de la API"
"$API/.venv/bin/pip" install --quiet -r "$API/requirements.txt"

echo
echo "Listo. Versiones instaladas:"
"$API/.venv/bin/pip" list 2>/dev/null | grep -Ei "^(fastapi|uvicorn|psycopg|psycopg-pool|itsdangerous) "
echo
echo "La API necesita su configuración (DATABASE_URL y SECRET_KEY)"
echo "y una base de datos preparada. Mira el README."
