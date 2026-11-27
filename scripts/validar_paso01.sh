#!/usr/bin/env bash
# Ejecutar con bash desde cualquier carpeta; emplea el entorno virtual activado.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_clamav_validation.py' -v
python3 lab_clamav_validation.py --run
