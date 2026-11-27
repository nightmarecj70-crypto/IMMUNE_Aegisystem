#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
# Ejemplos propios para verificar el flujo; no una prueba ciega independiente.
mkdir -p reports
job_dir=$(mktemp -d reports/blind-master27-XXXXXX)
python3 lab_blind.py prepare --curated examples/blind_demo_v1.json --out "$job_dir/sealed"
python3 lab_blind.py predict --public "$job_dir/sealed/public.json" --out "$job_dir/predictions"
python3 lab_blind.py score --public "$job_dir/sealed/public.json" --answers "$job_dir/sealed/answers.private.json" --predictions "$job_dir/predictions/predictions.json" --out "$job_dir/scored"
printf 'Trabajo: %s\n' "$job_dir"
