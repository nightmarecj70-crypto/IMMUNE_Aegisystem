> Documento histórico de la edición 0.1.0. Para la entrega actual sigue README.md, PASO_A_PASO_WSL.md y VALIDACION_PASO2.md.

# Validación de entrega

Fecha: 2026-09-30 UTC. Suite independiente de esta edición: **34 pruebas, 32 aprobadas y 2 omitidas**, cero fallos; 3.402 s en este entorno. El registro íntegro está en `TEST_RESULTS.txt`.

Verificado mediante pruebas: confianza de origen exacto y expiración; señales que prevalecen sobre confianza; cambio de huella; fallo de antivirus que retira supresión; DOM estático; código Python sin ejecutar; rechazo de enlaces y archivos grandes; cola deduplicada y acotada; persistencia de hipótesis sin activar reglas; cuarentena, restauración sin sobrescritura y eliminación confirmada usando bytes benignos y un escáner simulado; rechazo de copia alterada; fallo de motor ausente; SLM ausente y modelo de hash incorrecto; salida simulada de conector conservada como hipótesis; límites reales de tiempo y volumen de salida de auxiliares.

Prueba de sistema adicional: una ejecución aislada de `harden()` confirmó mediante `prctl` que `dumpable=0` y `no_new_privs=1`. `systemd-analyze verify` aceptó la unidad y `bash -n` aceptó el instalador. No se instaló ni arrancó el servicio en este entorno. Esos checks no demuestran resistencia ante malware ni root.

Omisiones:
- Sandbox real: bubblewrap está presente, pero el sondeo agotó el plazo; no se verificó aislamiento efectivo aquí.
- Motor antivirus real: no hay ClamAV/bases en este entorno. El ensayo EICAR requiere `IMMUNE_TEST_CLAMAV=1` en el equipo preparado.

SLM: el conector se recorrió con un doble de proceso y con estados de error; **no hubo inferencia con un modelo real**. Se requiere GGUF y binario local, más sandbox operativo. No se han medido calidad, latencia, consumo real ni resistencia a instrucciones maliciosas incluidas en las entradas.

## Fallos encontrados y correcciones

1. Un diagnóstico fallido de ClamAV podía conservar la supresión de repetición de un dominio aprobado. Ahora queda `incomplete` y retira la supresión; hay regresión.
2. Restauración de una copia alterada: ahora se comprueba su hash antes de restaurar y de purgar; hay regresión.
3. Auxiliar que cierra stdout y sigue ejecutándose: el timeout de espera se convierte en un resultado de error controlado y se termina el grupo; hay regresión.
4. Sondeo de sandbox muy lento: el diagnóstico de disponibilidad usa tres segundos, sin ejecución alternativa fuera del sandbox.
5. Cola: transacción inmediata evita carreras entre la consulta del límite y la inserción; límite de cien trabajos y doscientas hipótesis.

## Criterio de aceptación pendiente en VM

Ejecutar la suite en Ubuntu, registrar omisiones, instalar el motor real si se usará, comprobar aislamiento efectivo, aportar modelo y reproducir inferencia. Después medir controles legítimos y sospechosos externos nuevos. No deben presentarse los 32 casos locales como tasa de protección, certificación antivirus ni cumplimiento universal de los tres pilares.

Corrección posterior: consulta `CORRECCION_PRUEBA_SLM.md` para el fallo de portabilidad reportado en WSL.
