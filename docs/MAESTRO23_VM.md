# Paso 23 · SQLite y discos lentos

## Objetivo
Reducir trabajo repetido de SQLite y permitir agrupar auditoría ya disponible, conservando WAL, synchronous=FULL, confianza y confirmación inmediata de eventos individuales. No garantizar velocidad en HDD/eMMC ni bajar la durabilidad para obtener cifras mejores.

## Qué se construye e integración
- `immune_local/storage.py`: único módulo previo modificado. Añade índices para buscar/deduplicar trabajos y reclamar pendientes. Fija una caché sugerida de páginas de 2 MiB por conexión; no es un límite de RAM del proceso. Mantiene el timeout previo de 5 segundos y synchronous=FULL. La poda conserva los 2000 eventos más recientes usando un umbral de clave primaria.
- `Store.event_many(items)`: inserta de 1 a 32 eventos ya disponibles en una transacción y aplica la poda una vez. Si la serialización o SQL fallan, no deja un lote parcial. No mantiene cola en RAM ni pospone la auditoría. `event(kind,data)` usa un lote de uno y conserva sus llamadas existentes. Los flujos anteriores no se agrupan automáticamente: la ventaja de commits exige utilizar event_many cuando se tengan varios eventos juntos.
- `immune_local/sqlite_lab.py` y `lab_sqlite.py`: crean dos bases ficticias nuevas, comparan el SQL anterior de auditoría individual con lotes de 32, verifican contenido, consultas, índices, integridad y contención. La referencia usa el SQL anterior sobre Store actual: no compara versiones completas ni mide por separado cada cambio.
- `tests/test_master_sqlite.py`: 18 pruebas nuevas con bases temporales.
- `scripts/validar_paso23.sh`: prueba lo nuevo y consumidores afectados por storage.

No se cambian firmas, reglas, muestras, SLM ni aprobaciones. No se aplica VACUUM, no se elimina el estado previo ni se copian tus bases al paquete. Al abrir una base existente con este Store se crean los índices faltantes; eso puede requerir escrituras y tiempo. Para esta validación utiliza las bases nuevas que genera el laboratorio.

## Cómo ejecutar en Ubuntu VM
Descarga el ZIP y extrae su carpeta completa en Carpeta personal → proyectos. Abre una terminal y ejecuta una línea cada vez:

```bash
cd ~/proyectos/immune_maestro_paso23
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso23.sh
```

No uses sudo. No reutilices carpetas de estado de otros pasos. El laboratorio crea sus bases bajo reports/sqlite-master23-... automáticamente. Las regresiones aquí sí se repiten porque se modificó el almacenamiento común.

Esperado: 18 pruebas nuevas OK; 38 de memoria de snapshots OK; 34 de núcleo y 40 de capas sin fallos. Algunas pruebas reales opcionales pueden aparecer skipped según el entorno y sus variables. Un skipped no es una prueba aprobada de ese componente. No se requiere volver a activar los motores para comprobar este cambio SQLite.

El informe final debe mostrar:
- status: measurement_completed y checks_passed: true.
- previous_sql_reference: 96 eventos exactos y 96 commits.
- current_batched: 96 eventos exactos y 3 commits.
- reads_added_changes: 0 en ambas mediciones.
- reader_during_write y competing_writer_busy_observed: true.
- synchronous: 2 (FULL), journal_mode: wal, cache_size: -2048.
- quick_check: ok; query_plan menciona jobs_sha_status.

Los tiempos variarán. No existe un mínimo de rapidez para aprobar: se valida contabilidad, atomicidad e integridad de la operación, no una promesa de menos de 5 ms.

## Verlo en el navegador
El laboratorio imprime la ruta de report.html. Ábrela con el gestor de archivos de Ubuntu. También puedes utilizar el panel del Paso 22 incluido en este paquete:

```bash
python ui_immune.py serve --reports reports
```

En Firefox de la VM abre http://127.0.0.1:8766, pega la clave de esa sesión y pulsa Consultar. Detén cualquier panel anterior con Ctrl+C si ese puerto está ocupado. El panel conserva su resumen breve; para las cifras completas utiliza report.html o report.json del Paso 23.

## Pruebas realizadas al entregar
18 nuevas + 38 confianza + 34 núcleo + 40 capas: 130 pruebas registradas, 127 ejecutadas aprobadas y 3 omitidas. Omisiones locales: aislamiento real no disponible, ClamAV real opcional y observación real opcional. No se ocultaron fallos. Laboratorio real SQLite completado: 96 → 3 commits, mismo contenido exacto, lectura concurrente conservada, escritor competidor bloqueado, quick_check ok. No se ejecutó el SLM ni malware. Los datos fueron ficticios.

## Análisis de fallos y correcciones
- database is locked: no se trata como éxito ni se cambia confianza. Cierra otros procesos que estén usando la base de laboratorio y comparte el fallo si persiste. La prueba de contención deliberada debe registrar el bloqueo como observado.
- checks_failed/failed: el informe conserva el fallo; no declarar el paso aprobado. Comparte error y reporte.
- tiempos mayores que los anteriores: son posibles por caché, planificación y almacenamiento. No modificar synchronous a OFF/NORMAL para esconderlo.
- índices no presentes: comparte query_plan y la versión SQLite del entorno.

## Límites
No se usó un disco lento físico ni emulación fiel de HDD/eMMC. No se midieron escrituras físicas, fsync, energía, temperatura, fallos eléctricos o estabilidad de 48 horas. El benchmark caliente y pequeño no equivale a navegación continua ni al rendimiento de todas las cachés. WAL puede crecer cuando lectores retienen transacciones; este paso no garantiza un tamaño máximo ni implementa la política LRU del Paso 25. La caché de hipótesis conserva su implementación separada. La reducción de commits de lotes no representa automáticamente una mejora igual en todos los flujos de IMMUNE.

Referencias: https://www.sqlite.org/pragma.html y https://www.sqlite.org/wal.html.
