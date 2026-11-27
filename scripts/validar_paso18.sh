#!/usr/bin/env bash
set -eu
# Solo pruebas nuevas: reloj inyectado, sin red ni ejecución de muestras.
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_snapshot_trust.py -v
