#!/usr/bin/env bash
set -eu
# Pruebas nuevas con dobles del motor y copias de laboratorio.
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_av_retention.py -v
