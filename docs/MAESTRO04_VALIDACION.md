# Validación del Paso maestro 4

## Entorno y tests

Linux, Python 3.12.14. El entorno tiene espacios de nombres de PID diferentes de la vista de /proc. Esta medición no se hizo en tu VM.

- 48 tests específicos: OK.
- Suite completa: 367 descubiertos; 364 ejecutados correctamente; 3 omitidos.
- Omisiones: prueba de sandbox real no disponible aquí, prueba real de ClamAV opcional y observación real opcional. No se presentan como aprobadas. En tu VM activa `IMMUNE_TEST_CLAMAV=1 IMMUNE_TEST_OBSERVATION=1`.

## Ejecución real de referencia

Reposo 3 segundos + carga 30 segundos; muestreo de 0.5 segundos; objetivo 25 pases/segundo; 24 casos sintéticos por pase.

| Medida del auxiliar durante carga | Resultado |
|---|---:|
| CPU media, respecto a un núcleo lógico | 3.9264 % |
| RSS máximo entre muestras | 15.7539 MiB |
| RSS máximo del monitor entre muestras | 15.6836 MiB |
| Análisis completados | 17952 |
| Ritmo observado | 598.3975 casos/s |
| Pases que excedieron su intervalo objetivo | 0 |

Estado `completed`, sin errores. Temperatura `unavailable`: no hubo lecturas de sensores. No se midió la temperatura de una CPU física ni del host Windows. Las cifras de CPU/RAM pertenecen a esta carga limitada, no al producto completo ni a tu equipo. No son umbrales de aceptación ni certificación térmica.

## Fallos encontrados → corrección

La primera ejecución produjo dos fallos de integración: `test_live_fixed_workload_completed` y `test_live_load_intervals_recorded`. El monitor utilizaba directamente `os.getpid()` y el PID de Popen para buscar directorios numéricos en /proc. En este entorno esos PID pertenecen a un espacio de nombres distinto; aparecía `No such file or directory: /proc/8/stat` y no se obtenían intervalos CPU. El informe marcó `incomplete`, sin inventar ceros.

Se corrigió la lectura del monitor mediante /proc/self. El propio auxiliar publica el PID visible en su vista de /proc y su tiempo de inicio; el supervisor valida esa identidad. Para limpiar el proceso sigue usando el PID del hijo creado, dentro de su grupo propio. Se añadieron comprobaciones de que solo se muestreen monitor y auxiliar y de que la limpieza no señale un proceso ya terminado.

Tras la corrección pasaron las 48 pruebas específicas y la suite completa con las omisiones indicadas. También se comprobaron cancelación con informe parcial y agotamiento del plazo del supervisor. No se cambió el analizador del Paso 3.

## Evidencia

- `MAESTRO04_TESTS_NUEVOS.txt`: salida final de los tests específicos.
- `MAESTRO04_TESTS_COMPLETOS.txt`: suite final, incluidas omisiones.
- `MAESTRO04_REFERENCIA/report.html`: informe local de 30 segundos.
- `MAESTRO04_REFERENCIA/report.json`: configuración, huellas, resultados y todas las muestras.

La evidencia no certifica aislamiento de tu VM, ausencia de sobrecalentamiento, estabilidad prolongada, rendimiento del SLM ni protección antivirus.
