#!/usr/bin/env bash
set -eu
# Banco de contabilidad: motores y observador doblados, sin malware ni red.
cd "$(dirname "$0")/.."
python -m unittest discover -s tests -p test_master_controlled_bench.py -v
