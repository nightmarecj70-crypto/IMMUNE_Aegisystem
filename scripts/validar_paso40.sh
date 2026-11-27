#!/usr/bin/env bash
# Verificar únicamente la candidata nueva; no iniciar tareas largas ni servicios.
set -eu
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p test_master_candidate40.py -v
python3 lab_candidate40.py --run
