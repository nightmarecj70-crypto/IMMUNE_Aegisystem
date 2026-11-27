#!/usr/bin/env bash
# Solo pruebas nuevas con archivos ficticios y metadatos locales.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_correlation.py' -v
