#!/usr/bin/env bash
set -eu
# No se ejecutan muestras: dobles de ClamAV y del observador del sandbox.
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_ambiguity_review.py -v
