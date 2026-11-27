# IMMUNE · Plan maestro · Paso 01

Entrega incremental sobre `immune_linux_slm_paso9`, con su núcleo conservado.
No es un producto comercial ni una certificación antivirus. Los 30 pasos son
un programa de desarrollo y validación, no 30 garantías de éxito.

## Objetivo

Cerrar la validación pendiente del adaptador real de ClamAV con dos entradas
fijas: EICAR benigno y un control textual. Ninguna muestra se ejecuta. El análisis
es local; obtener paquetes y actualizar las bases requiere internet previamente.

## Qué se construye

- Un verificador que llama al adaptador existente `immune_local/clamav.py`.
- Informe HTML local, JSON y auditoría JSONL, en una carpeta nueva por corrida.
- Comprobación de estados, huellas, firma EICAR y coherencia de versiones.
- Estados explícitos: `passed`, `failed`, `unavailable`, `inconclusive`, `error`.
- Veinte regresiones con dobles: no sustituyen la ejecución real en la VM.
- Guía completa de VM y plan de los 30 pasos con criterios de aceptación.

## Archivos

| Archivo | Función |
|---|---|
| `lab_clamav_validation.py` | Comando de ejecución y códigos de salida. |
| `immune_local/clamav_validation.py` | Casos fijos, evaluación, auditoría e informes. |
| `scripts/validar_paso01.sh` | Ejecuta las regresiones nuevas y la prueba real. |
| `tests/test_master_clamav_validation.py` | Veinte pruebas de errores, resultados e informes. |
| `docs/MAESTRO_PASO01_VM.md` | Instalación y ejecución, desde la VM Ubuntu. |
| `docs/PLAN_MAESTRO_30.md` | Orden de desarrollo, límites y criterios verificables. |
| `docs/MAESTRO_PASO01_DISENO.md` | Explicación del código y límites. |
| `docs/MAESTRO_VALIDACION.md` | Resultados de esta entrega y omisiones. |
| `docs/README_HEREDADO_PASO9.md` | Documentación anterior conservada. |

Los documentos `PASO*`, `STEP*` y sus resultados son históricos. No representan
pruebas nuevas de esta entrega. La versión del núcleo sigue siendo 0.8.0;
las capas siguen siendo 0.9.0; el verificador se identifica como `master-01.0`.

## Cómo ejecutar / probar

Lee primero `docs/MAESTRO_PASO01_VM.md`. Resumen desde esta carpeta y con el venv activo:

```bash
python -m unittest discover -s tests -p test_master_clamav_validation.py -v
bash scripts/validar_paso01.sh
```

Esperado con ClamAV y bases oficiales disponibles:

```text
control: no_match | passed | ...
eicar: matched | passed | ...
Resultado: passed
VERIFICADO: EICAR reconocido y control sin coincidencias en esta ejecución.
```

El informe se guarda en `reports/clamav-<identificador>/report.html`.
Abre ese archivo con Firefox dentro de la VM; no hace falta localhost ni token.
El script termina con código 0 únicamente si los dos casos pasan. Código 1:
resultado distinto al esperado. Código 2: bloqueo o error técnico/no concluyente.

No se han añadido dependencias Python. Usa Python 3.10 o posterior en Linux.
El modelo GGUF no está incluido ni se carga en este paso. El script no instala
paquetes, cambia AppArmor, descarga bases ni modifica reglas de confianza.

## Pruebas → análisis de fallos → correcciones

Consulta `docs/MAESTRO_VALIDACION.md`. Un motor ausente produce `unavailable`,
no una prueba omitida silenciosamente ni un resultado de archivo seguro.
Fallo de auditoría antes del análisis: no se inicia el motor. Fallo al guardar
resultados: código no cero; no se presenta una ejecución guardada como aprobada.

## Límite de esta entrega

EICAR es una comprobación de integración. No mide sensibilidad/especificidad
con malware real, no prueba cuarentena/restauración, no descubre zero-days,
no evalúa el SLM y no demuestra fiabilidad comercial.
