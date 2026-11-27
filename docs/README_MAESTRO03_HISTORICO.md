# IMMUNE · Plan maestro · Paso 3

Calibración del analizador Python AST local. Proyecto completo: conserva el núcleo y las pruebas de los pasos anteriores.

En los 24 casos conocidos, las señales de revisión permanecen en 10/10 y los controles con alerta bajan de 3/10 a 1/10. K09 reconoce división aritmética literal; K10 descarta la rama imposible de `if False`. K03 conserva revisión por `shell=True`.

El analizador activo cambia a `master-03.0`. No se ejecutan muestras ni el SLM; no se promueven automáticamente hipótesis a reglas. Estos resultados son del proyecto, no una tasa de protección real.

## Ejecutar en Ubuntu, dentro de la carpeta extraída

```bash
cd ~/proyectos/immune_maestro_paso03
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso03.sh
```

La guía completa de extracción, pruebas y apertura del informe está en [docs/MAESTRO03_VM.md](docs/MAESTRO03_VM.md).

## Archivos principales

| Archivo | Función |
|---|---|
| `immune_local/code_structure_current.py` | Analizador activo calibrado; lo utilizan `review-code` y la caché AST. |
| `immune_local/code_structure_step02.py` | Referencia congelada del Paso 2. |
| `immune_local/calibration_audit.py` | Comparación antes/después, recuentos completos y HTML local. |
| `lab_ast_calibration.py` | Laboratorio de texto; no importa las muestras. |
| `examples/master03_contrasts.json` | 20 contrastes sintéticos, con etiquetas del proyecto. |
| `tests/test_master_calibration.py` | 33 tests de contraste, alcance, informes e integración. |
| `scripts/validar_paso03.sh` | Ejecuta pruebas nuevas y genera el informe. |
| `docs/MAESTRO03_DISENO.md` | Explicación, decisiones y límites. |
| `docs/MAESTRO03_VALIDACION.md` | Resultados locales y omisiones. |

Los documentos de otros pasos son históricos. `lab_transfer_audit.py` sigue reproduciendo el Paso 2 usando su referencia congelada; para esta entrega usa `lab_ast_calibration.py`.

El núcleo usa la biblioteca estándar de Python. No hay nuevas dependencias, modelo GGUF, claves ni bases antivirus en el ZIP. ClamAV y bubblewrap siguen siendo dependencias de sistema para sus pruebas opcionales. El siguiente paso del plan será medir consumo sostenido de recursos, incluida temperatura cuando existan sensores accesibles.
