#!/usr/bin/env bash
# Pruebas específicas; conservar el núcleo y sus resultados anteriores.
set -eu
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p 'test_master_release.py' -v
