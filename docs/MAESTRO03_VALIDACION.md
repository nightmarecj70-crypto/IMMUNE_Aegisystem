# Validación local del Paso maestro 3

Entorno de desarrollo: Linux, Python 3.12.14. Estas comprobaciones no sustituyen tu VM.

- Tests nuevos: 33 ejecutados, OK.
- Suite completa: 319 descubiertos, 316 ejecutados, OK; 3 omisiones.
- Omisiones: sandbox real no disponible aquí; ClamAV real y observación real requieren activación explícita. No se presentan como aprobadas.
- Lote conocido: revisión con señal 10/10 → 10/10; controles con señal 3/10 → 1/10; cobertura parcial 11 → 11.
- Contrastes del proyecto: revisión con señal 12/13 → 13/13; controles con señal 6/7 → 0/7. El caso F07 comprueba que una asignación imposible a nivel módulo no esconda la identidad del builtin.
- Solo K09 y K10 cambian en el lote congelado. K03 sigue pendiente.

Se comprobaron condiciones variables y con efectos, ramas else, ámbitos locales, entrada dinámica, shell, sintaxis fuera del subconjunto, ausencia de ejecución, escape HTML, persistencia de informes, rechazo de lote alterado e integración de la CLI activa.

No hubo fallos en los tests nuevos ni en la suite anterior durante esta entrega. El aviso pendiente es la disponibilidad de motores reales en el entorno de desarrollo. En tu VM ejecuta la suite con `IMMUNE_TEST_CLAMAV=1 IMMUNE_TEST_OBSERVATION=1` para incluirlos; revisa toda omisión.

Los logs de desarrollo están en `MAESTRO03_TESTS_NUEVOS.txt` y `MAESTRO03_TESTS_COMPLETOS.txt`. La comparación de referencia es `MAESTRO03_REFERENCIA/report.html` con su JSON; se genera de nuevo en tu VM mediante `lab_ast_calibration.py`.

No se midió temperatura ni carga sostenida, no se ejecutó un modelo real y no se validó protección comercial o detección de zero-days.
