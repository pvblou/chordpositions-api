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
  if [ -n "${SEED_OWNER_EMAIL}" ]; then
    python manage.py seed_demo --email "${SEED_OWNER_EMAIL}"
  else
    echo "SEED_DEMO activo, pero SEED_OWNER_EMAIL no está definido. Se omite el catálogo de ejemplo."
  fi
fi
