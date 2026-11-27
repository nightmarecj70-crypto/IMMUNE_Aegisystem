# Paso maestro 4 · guía completa en tu VM Ubuntu

## Objetivo

Medir cuánto CPU y RAM consumen el auxiliar AST y su monitor con una carga de texto repetida. Comprobar si Ubuntu permite leer sensores. No se ejecuta malware, ninguna muestra ni el SLM.

## 1. Descargar y ubicar la carpeta

1. Descarga `immune_maestro_paso04.zip` desde el navegador de tu VM.
2. Abre **Archivos → Descargas**. Haz clic derecho sobre el ZIP → **Extraer aquí**.
3. Localiza la carpeta `immune_maestro_paso04` que contiene `immune.py`, `lab_resource_usage.py`, `tests` e `immune_local`. Si hay una carpeta exterior adicional, entra hasta encontrar esos archivos.
4. Mueve esa carpeta a tu carpeta personal → `proyectos`. Conserva el Paso 3 en su propia carpeta.

## 2. Abrir la terminal y el entorno virtual

Pulsa **Ctrl+Alt+T**. Ejecuta una línea cada vez:

```bash
cd ~/proyectos/immune_maestro_paso04
pwd
ls immune.py lab_resource_usage.py tests
python3 -m venv venv
source venv/bin/activate
python --version
```

Debes estar en `/home/charls/proyectos/immune_maestro_paso04` y ver `(venv)` en la terminal. Si `cd` dice que no existe la carpeta, vuelve al paso 1 antes de ejecutar otra cosa. No trabajes desde `llama.cpp` ni desde la carpeta del Paso 3.

No hay dependencias Python nuevas. Si falta `venv`, instala `python3-venv` con `sudo apt install python3-venv` y repite la creación. Para este laboratorio no necesitas sudo, internet ni instalar sensores adicionales.

## 3. Prueba específica y medición corta

Cierra otras tareas pesadas dentro de la VM para hacer más comparable la medición. No cambies su cantidad de RAM o CPU durante la ejecución.

```bash
bash scripts/validar_paso04.sh
```

Primero deben terminar los 48 tests específicos con `OK`. Después el laboratorio tarda aproximadamente 33 segundos: 3 de reposo y 30 de carga, más inicio y escritura del informe. Durante ese tiempo la terminal puede no mostrar novedades. Al finalizar, espera `status: completed` y `measurement_completed: true` en el JSON del informe.

`completed` significa que terminó la medición y hubo intervalos CPU válidos en ambas fases. No significa que el consumo sea comercialmente aceptable ni que IMMUNE ya impida sobrecalentamientos.

## 4. Abrir el informe

Al final aparecerá tu ruta real, por ejemplo:

```text
/home/charls/proyectos/immune_maestro_paso04/reports/resources-master04-XXXX/report.html
```

Copia **la ruta que te muestra tu terminal**, abre Firefox o Chrome de la VM y pega `file://` seguido de ella en la barra de direcciones. No pegues literalmente `XXXX`.

También puedes abrir **Archivos → proyectos → immune_maestro_paso04 → reports → carpeta recién creada**, y abrir `report.html` con el navegador.

No se necesita localhost, servidor HTTP, token ni extensión. El enlace del informe permite abrir `report.json`, que contiene todas las muestras.

## 5. Interpretar los resultados

| Campo | Significado |
|---|---|
| `idle` | Auxiliar en reposo, con el monitor muestreando. |
| `load` | Auxiliar analizando el lote fijo a ritmo limitado. |
| `worker_cpu_mean_percent_one_core` | CPU media del auxiliar en los intervalos medidos; 100% equivale a un núcleo lógico. |
| `worker_rss_mib.max` | Mayor estimación RSS del auxiliar entre las muestras, en MiB. |
| `monitor_rss_mib.max` | Mayor estimación RSS del monitor entre las muestras. |
| `sum_rss_mib_not_unique` | Suma RSS; puede contar memoria compartida más de una vez. |
| `worker_rss_sampled_change_mib` | Diferencia de RSS entre última y primera muestra de esa fase; no prueba una fuga. |
| `cases_analyzed` | Análisis AST realmente completados. |
| `cases_per_second_observed` | Ritmo observado, no una promesa de rendimiento. |
| `pacing_overruns` | Pases que tardaron más que su intervalo objetivo. |
| `temperature.status` | `available` si hubo lecturas; `unavailable` si no se obtuvieron. |

Los valores numéricos cambiarán entre equipos y ejecuciones. No tienes que reproducir exactamente los de mi entorno.

**En Hyper-V es posible que no se expongan sensores.** Si CPU y RAM se midieron y la temperatura dice `unavailable`, el laboratorio puede terminar correctamente. La medición térmica queda pendiente; no significa temperatura cero ni demuestra que el host Windows esté fresco. Si hay lecturas, revisa sus etiquetas: pueden pertenecer a otro componente o ser virtuales.

## 6. Repetir con más tiempo

Si la prueba corta termina correctamente, ejecuta una medición de dos minutos:

```bash
python lab_resource_usage.py --duration 120
```

Tardará aproximadamente 123 segundos y guardará un informe nuevo. Para esta entrega el máximo permitido son 300 segundos de carga. No es la prueba de 48 horas del plan.

Si necesitas interrumpir, pulsa **Ctrl+C una vez**. El supervisor detiene únicamente su auxiliar y guarda un informe parcial con `cancelled`. Una ejecución cancelada no equivale a una medición completada. Tras volver a la terminal, puedes ejecutar otra prueba.

## 7. Suite completa en tu VM

Cuando termine la medición, ejecuta por separado:

```bash
IMMUNE_TEST_CLAMAV=1 IMMUNE_TEST_OBSERVATION=1 python -m unittest discover -s tests -v
```

Se deben descubrir 367 tests. Debe terminar en `OK`. Si aparece `skipped`, copia el motivo; si aparece `FAILED`, copia el fallo y detente antes de seguir. No ejecutes la suite simultáneamente con la medición que quieras comparar.

## 8. Qué enviar

Comparte el final de las pruebas y estos campos del informe: `status`, resumen `idle`, resumen `load`, `temperature`, `worker_result` y `errors`. No hacen falta todas las muestras.

Si aparece `incomplete`, la medición no quedó validada. El JSON conserva los datos disponibles y el motivo; no conviertas datos ausentes en ceros. Si faltan permisos de `/proc`, no ejecutes todo con sudo para ocultar el problema: comparte el error.
