# IMMUNE · Plan maestro · Paso 02

## Objetivo

Auditar los 24 casos conocidos de `transfer_project_v1` y corregir cuatro
omisiones del analizador estático. Ninguna muestra se ejecuta; no se usa SLM.
Entrega completa sobre `immune_maestro_paso01`. No sobrescribas esa carpeta.

## Qué se construyó

- Analizador activo `master-02.0`: recorre try/except/else/finally y comprensiones;
  reconoce os.system y builtins.eval/exec, incluidos alias.
- Conserva la incertidumbre de rutas, excepciones, iteraciones y llamadas desconocidas.
- Integración en `immune.py review-code` y `immune_layers.py review-cached`.
- La clave de caché incluye el código del analizador actual; no reutiliza resultados
  de la implementación anterior con la clave nueva.
- Informe antes/después con los 24 casos, huellas, notas, cobertura y errores.
- 31 pruebas nuevas: contrastes, sombreado de nombres, integración e informes.

## Resultado del lote conocido

| Recuento, incluidos los parciales | Antes | Después |
|---|---:|---:|
| Casos etiquetados review con señal | 6/10 | 10/10 |
| Casos review sin señal | 4/10 | 0/10 |
| Controles con señal (falsas alarmas del lote) | 3/10 | 3/10 |
| Casos con cobertura parcial | 11/24 | 11/24 |
| Casos ambiguos | 4 | 4 |

Cambian las señales de V05, V06, V07 y V08. K03, K09 y K10 siguen siendo falsas
alarmas. Este conjunto ya se utilizó para desarrollar correcciones: NO es una
prueba independiente, ni 100% de detección de malware o zero-days.

## Archivos

| Archivo | Función |
|---|---|
| `immune_local/code_structure_current.py` | Analizador activo nuevo. |
| `immune_local/code_structure.py` | Referencia histórica conservada sin cambios. |
| `immune_local/result_cache.py` | Analizador activo y nueva huella de implementación. |
| `immune_local/cli.py` | Conecta `review-code` al analizador nuevo. |
| `immune_local/transfer_audit.py` | Comparación, recuentos completos y HTML. |
| `lab_transfer_audit.py` | Ejecutable de auditoría. |
| `scripts/validar_paso02.sh` | Pruebas nuevas y generación del informe. |
| `tests/test_master_coverage.py` | 31 regresiones/contrastes. |
| `docs/MAESTRO02_VM.md` | Guía paso a paso en Ubuntu. |
| `docs/MAESTRO02_DISENO.md` | Explicación, fallos, correcciones y límites. |
| `docs/MAESTRO02_VALIDACION.md` | Evidencia ejecutada aquí. |

## Cómo ejecutar/probar

Desde la carpeta extraída en la VM:

```bash
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso02.sh
```

No requiere nuevas dependencias, internet, ClamAV ni modelo para esta auditoría.
Abre el archivo `report.html` cuya ruta imprime la terminal, con Firefox dentro
de Ubuntu. No hace falta localhost ni token.

## Pruebas → fallos → correcciones

Consulta `docs/MAESTRO02_VALIDACION.md`. Aquí: 286 pruebas descubiertas,
283 aprobadas y 3 omitidas por entorno/opciones. En tu VM, para la suite completa:

```bash
mkdir -p reports
set -o pipefail
IMMUNE_TEST_OBSERVATION=1 IMMUNE_TEST_CLAMAV=1 python -m unittest discover -s tests -v 2>&1 | tee reports/suite-paso02.txt
```

Con el ClamAV y sandbox que ya comprobaste, en Python 3.12 se esperan 286 pruebas
sin omisiones. No ocultes cualquier fallo u omisión que aparezca.

## Qué cambia y qué permanece

Se cambia explícitamente el analizador determinista al instalar esta entrega.
No se promueven reglas automáticamente desde el SLM ni se añade confianza.
`scan` sigue siendo el flujo de filtros rápidos/ClamAV; usa `review-code` o
`review-cached` para el analizador estructural nuevo. Las herramientas antiguas
`lab_*` conservan sus referencias históricas; el informe vigente de este paso
es `lab_transfer_audit.py`. ClamAV, sandbox y verificador del Paso 1 se conservan.
Los documentos de pasos anteriores contienen resultados históricos, no una
revalidación actual. El núcleo conserva su versión 0.8.0 y capas 0.9.0; el nuevo
analizador se identifica separadamente como `master-02.0`.
