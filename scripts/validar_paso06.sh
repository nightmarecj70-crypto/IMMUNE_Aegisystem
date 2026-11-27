#!/usr/bin/env bash
# Ejecutar únicamente las pruebas nuevas, sin sudo ni cambios de sistema.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_chunking.py' -v
