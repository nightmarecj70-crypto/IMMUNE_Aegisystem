#!/usr/bin/env bash
# Solo análisis estático y pruebas controladas; no carga ClamAV ni el SLM.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p 'test_master_coverage.py' -v
python3 lab_transfer_audit.py
