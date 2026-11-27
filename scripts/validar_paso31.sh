#!/usr/bin/env bash
# Ejecutar solo pruebas de la capa nueva.
set -eu
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p 'test_master_active_flow.py' -v
python3 flow_immune.py
