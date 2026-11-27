#!/usr/bin/env bash
# Ejecutar desde la carpeta del proyecto con el entorno virtual activado.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_platform.py -v
python -m unittest discover -s tests -p test_master_authorized_sandbox.py -v
python -m unittest discover -s tests -p test_master_sandbox_trace.py -v
python lab_platform.py --probe-filter
