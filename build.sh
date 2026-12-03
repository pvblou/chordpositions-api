#!/usr/bin/env bash
# Build script para Render.
# Instala dependencias, recolecta estáticos, migra la base y opcionalmente
# carga los datos de demostración.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate --no-input

if [ "${SEED_DEMO}" = "True" ] || [ "${SEED_DEMO}" = "true" ]; then
  python manage.py seed_demo
fi
