#!/usr/bin/env bash
# Detenerse ante cualquier fallo: la prueba nativa exige ptrace en la VM.
set -eu
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s tests -p test_trace_retention40r1.py
python3 -m unittest discover -s tests -p test_tracecheck40r1.py
python3 -m unittest discover -s tests -p test_master_sandbox_trace.py
python3 -m unittest discover -s tests -p test_master_integrated.py
python3 -m unittest discover -s tests -p test_master_candidate40.py
python3 lab_candidate40.py --run
