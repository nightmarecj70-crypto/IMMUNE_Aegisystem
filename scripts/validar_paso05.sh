#!/usr/bin/env bash
# Pruebas de instalación con dobles; no invocar apt, sudo ni cambiar AppArmor.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_setup.py' -v
