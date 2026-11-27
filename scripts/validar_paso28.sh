#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
# Comprobar piezas nuevas sin repetir ensayos ni instalar servicios.
python3 -m unittest discover -s tests -p test_master_package.py -v
