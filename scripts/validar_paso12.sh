#!/usr/bin/env bash
# Pruebas nuevas con auxiliares Linux benignos y presupuestos de memoria.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_memory.py' -v
