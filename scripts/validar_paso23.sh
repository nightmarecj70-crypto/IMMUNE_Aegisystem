#!/usr/bin/env bash
# Storage cambió: verificar los consumidores de confianza y caché pertinentes.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_sqlite.py -v
python -m unittest discover -s tests -p test_master_snapshot_trust.py
python -m unittest discover -s tests -p test_core.py
python -m unittest discover -s tests -p test_evolution_layers.py
python lab_sqlite.py
