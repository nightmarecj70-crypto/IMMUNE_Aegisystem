# IMMUNE — capas evolutivas Paso 9

Núcleo Paso 8 intacto (0.8.0); CLI optativo de capas 0.9.0. Esta carpeta permite desarrollar mientras la copia del Paso 8 se prueba en VM.

**Objetivo:** observación dinámica de programas benignos y caché local de metadatos con confianza explícita. No es todavía un detonador general de archivos sospechosos ni un sistema de aprendizaje autónomo.

## Archivos
- immune_local/detonation_lab.py: perfil bubblewrap y observación strace, solo fixtures fijos.
- immune_local/result_cache.py: tabla SQLite indexada, TTL, invalidación, origen exacto y capacidad acotada.
- immune_layers.py: comandos nuevos sin cambiar immune.py.
- lab_cache_benchmark.py: medición de consultas y revisiones con caché.
- tests/test_evolution_layers.py: 40 pruebas nuevas, incluida una integración live optativa.

## Cómo ejecutar/probar
Guía completa, con comandos y resultados esperados: **docs/PASO9_VM.md**.

```bash
python -m unittest discover -s tests -v
python lab_vm_baseline.py
python lab_cache_benchmark.py
python immune_layers.py --state ./estado_capas9 review-cached examples/code_sample.txt
```

En VM preparada, con bubblewrap/strace instalados:

```bash
python immune_layers.py --state ./estado_capas9 observe-lab control --execute-benign
```

No se necesita SLM ni GPU para estas capas. No se ejecutan archivos proporcionados por el usuario. La aprobación de un origen no evita revisar cambios y señales cuando se presenta otro snapshot.

## Pruebas → fallos → correcciones
235 pruebas: 232 aprobadas y 3 omitidas en este entorno. El intento dinámico real quedó unavailable por restricción NETLINK_ROUTE del entorno; no se declara validado. El benchmark local dio 500/500 lecturas por debajo de 5 ms; no es garantía para otro equipo ni medición de temperatura.

Explicación detallada y límites: **docs/PASO9_DISENO.md**. Registros: docs/STEP9_TESTS.txt, STEP9_BENCHMARK.txt y STEP9_SANDBOX_UNAVAILABLE.json. La guía antigua PASO8_WSL.md describe solo el núcleo anterior; para estas capas usa PASO9_VM.md.
