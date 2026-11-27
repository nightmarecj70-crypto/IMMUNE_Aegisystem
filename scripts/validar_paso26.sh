#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
# Utiliza el intérprete del entorno activo; no inicia la prueba prolongada.
python3 -m unittest discover -s tests -p test_master_soak.py -v
