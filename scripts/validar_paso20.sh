#!/usr/bin/env bash
set -eu
# Archivos y auxiliares benignos propios; no instalar servicios ni tocar procesos ajenos.
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_self_defense.py -v
