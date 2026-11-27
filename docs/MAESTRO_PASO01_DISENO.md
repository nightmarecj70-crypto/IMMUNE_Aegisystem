# Paso 1: explicación del código, fallos y límites

## Objetivo → qué se construye

Hacer verificable la conexión existente entre IMMUNE y ClamAV, sin confundir
pruebas unitarias con motor real. Este módulo no cambia los archivos heredados
del núcleo, sus reglas, políticas ni modelos.

## Archivos y recorrido

1. `lab_clamav_validation.py` exige `--run`. Esto explicita que habrá dos análisis
   reales. Solo acepta carpeta de informes, no muestras arbitrarias ni comandos.
2. `run_validation` crea una carpeta nueva privada 0700. No reutiliza estados
   SQLite existentes. Fabrica el adaptador real, sin opción de simular desde CLI.
3. `Journal` escribe intento antes de analizar y resultado después. Confirma
   escrituras con flush/fsync. Si falla la auditoría inicial, no llama al motor.
   Si falla un resultado, no inicia la siguiente muestra.
4. `evaluate` usa control primero y EICAR después. Las muestras son bytes fijos
   que nunca pasan a eval, exec ni una shell. EICAR tiene 68 bytes y huella
   `275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f`.
5. El adaptador heredado usa `/usr/bin/clamscan`, consulta versión y envía los
   bytes por stdin. Exige bases oficiales, rechazo por antigüedad superior a
   siete días y límites de tamaño. No recibe opciones de eliminación.
6. `case_verdict` exige huella correcta, estado esperado y, para EICAR, nombre
   de firma que contenga EICAR (acepta variantes como Win.Test.EICAR_HDB-1).
7. `summarize` exige dos casos y la misma versión declarada. Cambios observados
   en los metadatos de bases entre inicio/fin producen resultado no concluyente.
8. `write_private` usa creación exclusiva y permisos 0600. El informe conserva
   hashes del código y auditoría, estados, versión, duración y entorno.
9. `render_report` escapa contenido del motor antes de insertarlo en HTML.
   Sin JavaScript ni recursos externos. El JSON contiene toda la evidencia.

## Criterios de decisión

| Observación | Resultado |
|---|---|
| Control no_match + EICAR matched con firma EICAR, coherentes | passed |
| Control señalado o EICAR omitido | failed |
| No existe clamscan | unavailable |
| Bases ausentes/antiguas, timeout, advertencias, heurística | inconclusive |
| Hash incompatible, estado inesperado | error |
| Cambia versión/base observada durante la corrida | inconclusive |
| Fallo de guardado | CLI termina con código 2 y no anuncia validación guardada |

Código de salida: 0 aprobación; 1 resultados distintos de los esperados;
2 bloqueo/error técnico. El script de shell conserva los códigos y se detiene
ante fallos. La prueba real no se omite automáticamente porque falte ClamAV.

## Pruebas → fallos → correcciones

Las veinte regresiones cubren los estados anteriores, ausencia de casos,
auditoría que falla, integridad de muestra, HTML, permisos, enlaces y códigos
CLI. Usan dobles declarados en Python; ningún resultado simulado se presenta
como evidencia de ejecución real en esta entrega. Ver `MAESTRO_VALIDACION.md`.

## Límites que siguen abiertos

- Dos casos no permiten estimar eficacia, precisión o tasa real de protección.
- El hash de auditoría detecta cambios respecto de ese hash, no impide a alguien
  con control del usuario reescribir tanto el archivo como el hash.
- Los metadatos de `/var/lib/clamav` son una observación del directorio habitual
  de Ubuntu; no prueban por sí solos qué bytes exactos cargó el motor. No hay
  bloqueo de actualización concurrente ni autenticación independiente de bases.
- El adaptador solo lee una cantidad limitada de salida a RAM, pero la captura
  temporal heredada no impone un máximo total de disco mientras corre ClamAV.
  Esto no se presenta como solucionado por el límite de lectura posterior.
- No hay cuota RAM/temperatura del motor en este paso. El plazo de 60 segundos
  puede ser insuficiente para cargar bases en hardware lento. No se oculta.
- El motor del sistema corre como el usuario; esta validación no lo introduce
  en bubblewrap. Se procesan únicamente las muestras benignas fijas.
- Puede quedar auditoría parcial si el disco falla. No es éxito. Un reporte
  anterior debe identificarse por su carpeta y fecha, no por su cercanía visual.
- Sin promesa de compatibilidad móvil, descubrimiento zero-day o inmunidad ante
  root/kernel. Un sandbox sin señales durante cinco segundos no prueba inocuidad.

## Fuentes de instalación y operación consultadas

- https://docs.clamav.net/manual/Usage/Scanning.html
- https://docs.clamav.net/manual/Usage/SignatureManagement.html
- https://docs.clamav.net/faq/faq-freshclam.html

Clamscan funciona sin clamd. FreshClam obtiene las bases oficiales antes del
análisis. No se envían muestras a un servicio en la nube por este flujo.
