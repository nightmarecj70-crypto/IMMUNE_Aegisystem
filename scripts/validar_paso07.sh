#!/usr/bin/env bash
# Pruebas nuevas con archivos ficticios; sin sudo ni ejecución de muestras.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_batch.py' -v
