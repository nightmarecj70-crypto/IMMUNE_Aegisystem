#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
# Solo comprobaciones nuevas; dobles de motor se identifican como pruebas.
python3 -m unittest discover -s tests -p test_master_integrated.py -v
