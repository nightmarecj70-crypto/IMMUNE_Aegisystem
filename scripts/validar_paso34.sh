#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p test_master_browser34.py -v
if command -v node >/dev/null; then node tests/browser34_extension.cjs; else echo 'Doble JS no ejecutado: Node no disponible; no impide la prueba manual de Firefox.'; fi
