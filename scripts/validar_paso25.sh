#!/usr/bin/env bash
# La caché cambió: comprobar LRU y consumidores de metadatos/confianza.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_lru.py -v
python -m unittest discover -s tests -p test_evolution_layers.py
python -m unittest discover -s tests -p test_master_snapshot_trust.py
python lab_lru.py
