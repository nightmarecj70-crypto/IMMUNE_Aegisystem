#!/usr/bin/env bash
# Pruebas y análisis de texto; ninguna muestra se ejecuta.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_calibration.py' -v
python3 lab_ast_calibration.py
