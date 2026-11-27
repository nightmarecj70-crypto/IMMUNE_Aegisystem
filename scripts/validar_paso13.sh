#!/usr/bin/env bash
# Dobles de sandbox, lectura segura y filtro real en un auxiliar benigno.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_authorized_sandbox.py' -v
