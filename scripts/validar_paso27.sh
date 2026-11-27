#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
# Solo pruebas del protocolo nuevo; no repetir el ensayo de 48 horas.
python3 -m unittest discover -s tests -p test_master_blind.py -v
