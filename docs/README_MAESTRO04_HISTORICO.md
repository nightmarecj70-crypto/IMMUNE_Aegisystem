# IMMUNE · Plan maestro · Paso 4

Medición local de CPU, RAM y sensores de temperatura disponibles durante una carga AST benigna y acotada. Proyecto completo, con el analizador calibrado del Paso 3 y todas las pruebas anteriores.

## Qué se construyó

- Auxiliar que lee los mismos 24 casos sintéticos como texto y los analiza repetidamente; nunca los ejecuta.
- Fase de reposo de 3 segundos y fase de carga de 30 segundos, a un ritmo objetivo de 25 pases/segundo.
- Monitor independiente de CPU y RSS del auxiliar y del propio monitor.
- Lectura opcional de sensores Linux. Su ausencia produce `unavailable`, no una temperatura inventada.
- Informe HTML y JSON con muestras, unidades, límites, huellas y errores.
- Límite de memoria virtual de 384 MiB para el auxiliar, prioridad reducida y tiempo máximo supervisado.

## Ejecutar en la VM Ubuntu

Extrae la carpeta `immune_maestro_paso04` y colócala en `~/proyectos`:

```bash
cd ~/proyectos/immune_maestro_paso04
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso04.sh
```

No hay dependencias nuevas. La guía detallada está en [docs/MAESTRO04_VM.md](docs/MAESTRO04_VM.md). El informe se abre como archivo local en Firefox o Chrome; no necesita HTTP, extensión ni token.

## Archivos

| Archivo | Función |
|---|---|
| `immune_local/resource_monitor.py` | Lectura de métricas, unidades, estadísticas e informe HTML/JSON. |
| `immune_local/resource_lab.py` | Auxiliar fijo, ritmo limitado, supervisión y limpieza de su proceso. |
| `lab_resource_usage.py` | Comando de medición y opciones acotadas. |
| `scripts/validar_paso04.sh` | Pruebas específicas y carga de 30 segundos. |
| `tests/test_master_resources.py` | Tests de unidades, datos ausentes, identidades, cancelación e integración. |
| `docs/MAESTRO04_DISENO.md` | Explicación de cada pieza y límites del método. |
| `docs/MAESTRO04_VALIDACION.md` | Resultados locales, fallos encontrados y correcciones. |

## Alcance

Este paso mide el auxiliar AST y su monitor, no la aplicación completa bajo navegación, ClamAV o SLM. RSS es una estimación muestreada. No se certifica ausencia de sobrecalentamiento ni fugas. Los sensores expuestos a una VM pueden faltar o no representar la CPU física; la temperatura del host Windows no se mide.

El analizador, las reglas de confianza y las respuestas defensivas no cambian. Los documentos de otros pasos son históricos. El siguiente Paso 5 será preparar la instalación automatizada del núcleo y verificar sus dependencias y aislamiento.
