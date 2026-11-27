#!/usr/bin/env bash
# Pruebas nuevas: SQLite temporal y conector doblado, sin inferencia real.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_hypothesis_cache.py' -v
