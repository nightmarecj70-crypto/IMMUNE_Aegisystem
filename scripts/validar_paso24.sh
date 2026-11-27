#!/usr/bin/env bash
# Solo módulos nuevos: el núcleo anterior no se modifica.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_low_memory.py -v
python lab_low_memory.py
