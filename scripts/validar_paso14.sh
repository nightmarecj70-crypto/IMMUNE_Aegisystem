#!/usr/bin/env bash
# Nuevas pruebas de monitor y regresión del punto de integración del Paso 13.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_sandbox_trace.py' -v
python3 -m unittest discover -s tests -p 'test_master_authorized_sandbox.py' -v
