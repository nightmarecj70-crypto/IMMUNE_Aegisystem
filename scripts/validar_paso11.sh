#!/usr/bin/env bash
# Solo las pruebas nuevas; incluye un auxiliar real sobre texto ficticio pequeño.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_stress.py' -v
