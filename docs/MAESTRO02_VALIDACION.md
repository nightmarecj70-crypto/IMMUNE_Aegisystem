# Paso maestro 2 · pruebas → fallos → correcciones

## Reproducción

Se añadieron primero 25 pruebas y se ejecutaron contra una copia sin corregir
del analizador anterior. Fallaron los casos de cobertura nueva, las conexiones
con CLI/caché aún ausentes y las comprobaciones que esperaban esas operaciones.
El registro íntegro está en `MAESTRO02_REPRODUCCION.txt`. No es una suite aprobada.

## Corrección

Se implementaron los cuatro recorridos/reconocimientos acotados, la invalidación
de alias, integración CLI/caché y huella nueva. Las 25 pruebas iniciales pasaron.
Después se añadieron seis pruebas de informes, integridad y un contraste de
reasignación walrus dentro de comprensión: **31 pruebas nuevas en total**.
Los registros intermedios y finales se conservan; el resultado vigente es
`MAESTRO02_SUITE_FINAL.txt`.

## Verificación ejecutada aquí

- Linux, Python 3.12.14.
- **286 pruebas descubiertas: 283 aprobadas y 3 omitidas.**
- Las 255 pruebas anteriores se conservan; no se editaron sus expectativas.
- Se omiten las dos pruebas opcionales de ClamAV/observación real y el sandbox
  no disponible en este entorno. No se afirma haberlas repetido con éxito aquí.
- CLI real `review-code`: operación `os_system_review`, versión `master-02.0`.
- CLI real `review-cached`, mismo contenido: primera consulta miss, segunda hit;
  la señal se conserva. Ver `MAESTRO02_INTEGRACION.json`.
- Informe de 24 casos: V05–V08 pasan de no señal a señal; K03/K09/K10 siguen
  señalados. Los once casos parciales y cuatro ambiguos permanecen visibles.
- El SLM no se cargó y las muestras no se ejecutaron.

## Referencias preservadas

`code_structure.py`, `coverage_eval.py`, ambos datasets del Paso 8 y su manifiesto
permanecen intactos. Los laboratorios anteriores pueden reproducir su referencia.
Los adaptadores de ClamAV, sandbox y el verificador maestro del Paso 1 no cambian.
Se modifican únicamente los imports de `cli.py`, el analizador/huella de
`result_cache.py`, el README/plan/documentación y se añaden archivos nuevos.

## Estado de aceptación

Implementación y regresión local comprobadas. Falta que el usuario repita la
suite e informe en su VM, donde sí ha verificado ClamAV y bubblewrap. Con ambos
activados y Python 3.12: se esperan 286 pruebas sin omisiones, pero debe comprobarse.
Python 3.10 omite explícitamente la regresión específica de except* (no soportado).

Esta entrega no certifica protección real ni rendimiento. El tiempo de análisis
del informe es orientativo y no es la medición sostenida del Paso 4.
