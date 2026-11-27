# Validación de la entrega · Plan maestro Paso 1

## Resultados ejecutados aquí

- Linux, Python 3.12.14.
- Suite completa: **255 descubiertas, 252 aprobadas, 3 omitidas**.
- Veinte regresiones nuevas: aprobadas; usan dobles de motor explícitos.
- Las 235 pruebas heredadas siguen en la suite. Los archivos Python heredados
  mantienen sus bytes; ver `MAESTRO_CORE_PRESERVADO.json`.
- Omisiones: ClamAV real opcional, observación real opcional y sandbox real no
  disponible por restricción de entorno. Ver motivos exactos en `MAESTRO_TESTS.txt`.

## Ejecución real solicitada al verificador

Se ejecutó el CLI de esta entrega (no un doble). Resultado: **unavailable**, código
2, porque aquí no existe `/usr/bin/clamscan`. Se guardaron ambos casos, informe
HTML/JSON y auditoría; nunca se anunció aprobación. Evidencia íntegra en
`EJECUCION_LOCAL_NO_DISPONIBLE/` y terminal en `MAESTRO_REAL_LOCAL.txt`.

Esto verifica el tratamiento de la ausencia del motor. **No verifica una detección
real de EICAR**. El paso está implementado, pero su aceptación real queda pendiente
de ejecutar la guía en la VM del usuario.

## Análisis de fallos y correcciones

- Se añadió exigencia de firma EICAR, además de `matched`: una firma ajena no
  basta para aprobar el contrato EICAR.
- Se exige huella y versión coherentes. Si cambia la versión declarada o los
  metadatos observados de las bases durante la prueba, el conjunto no se aprueba.
- Un fallo de auditoría interrumpe la secuencia; los errores de guardado no son éxito.
- Un error de ClamAV, base inválida/antigua, salida inesperada o timeout no se
  transforma en `no_match`.
- El informe escapa texto del motor para evitar interpretarlo como HTML ejecutable.
- No se sustituyó el ClamAV ausente por una firma casera ni se instaló un motor
  fuera de la VM para afirmar un éxito que no se observó.

## Criterio de cierre en VM

1. Veinte regresiones nuevas aprobadas.
2. `lab_clamav_validation.py --run`: resultado `passed` con control `no_match`
   y EICAR `matched`/firma EICAR, sin errores de persistencia.
3. Suite completa con `IMMUNE_TEST_OBSERVATION=1 IMMUNE_TEST_CLAMAV=1`:
   revisar todas las 255 pruebas y cualquier omisión. Se espera cero omisiones
   si las dependencias y el sandbox están disponibles.
4. Guardar versión de motor/bases y los tres archivos de la corrida real.

No se exige ni se ejecuta malware real. No se certifican otras familias de
amenazas, cuarentena, eliminación, zero-days, temperatura ni rendimiento móvil.
