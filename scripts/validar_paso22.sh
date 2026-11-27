#!/usr/bin/env bash
# Pruebas de la nueva interfaz; no repetir pruebas de componentes sin cambios.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_panel.py -v
