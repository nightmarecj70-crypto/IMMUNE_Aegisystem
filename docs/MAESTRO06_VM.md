# IMMUNE · Plan maestro · Paso 6

## Objetivo → qué se construye

Fragmentar texto local grande sin cargar el archivo completo. Es una pieza para el futuro análisis secuencial del Paso 7 y el SLM; este paso no analiza ni detecta amenazas.

`iter_chunks` es un generador: entrega un fragmento y continúa cuando el consumidor pide el siguiente. La ventana predeterminada es 8192 bytes, con 512 bytes de solapamiento para conservar algo de contexto. Prefiere cortes en saltos de línea; divide las líneas largas sin cortar caracteres UTF-8. Los offsets de bytes empiezan en cero, el final es exclusivo; las líneas empiezan en uno y la columna de caracteres en cero. Un fragmento puede comenzar a mitad de línea: no es necesariamente una unidad válida de Python.

## Archivos → funcionamiento e integración

- `immune_local/chunking.py`: API nueva para consumir fragmentos uno por uno. Cada objeto contiene texto, ubicación y tipo de corte. `metadata()` produce huella y ubicación sin texto.
- `lab_chunking.py`: crea una muestra benigna propia cuando no se indica archivo. Escribe un manifiesto JSONL, un resumen JSON y un informe HTML; no importa ni ejecuta el contenido.
- `tests/test_master_chunking.py` y `scripts/validar_paso06.sh`: comprobaciones nuevas de cobertura, límites, Unicode, archivos cambiados y resultados incompletos.

El núcleo del Paso 5 corregido permanece igual. No se cambia el contrato del analizador AST ni se conecta automáticamente el SLM. En el Paso 7, el consumidor podrá procesar cada fragmento, conservar sus coordenadas y marcar los resultados parciales. No pasar ventanas arbitrarias al AST como si conservaran funciones, importaciones o flujo completo.

## Cómo ejecutar/probar en tu VM Ubuntu

1. Descarga el ZIP desde el navegador de la VM. En Archivos, abre Descargas, haz clic derecho sobre el ZIP y elige Extraer aquí. Mueve la carpeta `immune_maestro_paso06` a `Carpeta personal/proyectos`. Conserva la carpeta del Paso 5.
2. Abre Terminal con Ctrl+Alt+T. Ejecuta una línea a la vez, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso06
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso06.sh
python lab_chunking.py
```

La preparación debe decir `prepared`; no repite las seis comprobaciones reales del Paso 5. Las pruebas nuevas deben decir `Ran 20 tests` y `OK`.

La demostración predeterminada produjo aquí `status: completed`, 71 fragmentos y tamaño máximo 8180 bytes, por debajo del límite 8192. No hace falta iniciar ClamAV, la extensión o una segunda terminal para esta demostración.

3. Copia la ruta que diga `Informe visual`. En Firefox de la VM, escribe `file://` seguido de esa ruta absoluta, por ejemplo `file:///home/charls/proyectos/immune_maestro_paso06/reports/chunking-XXXX/report.html`. Sustituye XXXX por la carpeta que realmente apareció. No se inicia localhost.
4. Comprueba `completed`, `samples_executed: false`, `slm_run: false`, `active_rules_changed: false` y máximo de bytes menor o igual que `window_bytes`.

Opcional: fragmentar una copia de texto propia, sin ejecutarla:

```bash
python lab_chunking.py --file examples/code_sample.txt
```

## Pruebas → análisis de fallos → correcciones

20 pruebas ejecutadas y aprobadas en el entorno de desarrollo con Python 3.12.14; demostración ejecutada con resultado completed. Se comprobó reconstrucción de cobertura de bytes, ubicaciones, solapamiento, líneas largas, UTF-8 multibyte, límites de archivo/fragmentos, lectura acotada, sustitución/modificación de archivo y salida de error del CLI. No se repitieron las pruebas del núcleo sin cambios ni se ejecutaron estas pruebas en tu VM.

No hubo fallos en estas ejecuciones. Las entradas inválidas son casos esperados de prueba: no se disimula su error. Si hay un error tras producir ventanas, el informe dice incomplete y el manifiesto parcial no debe usarse como lectura completa. Si ocurre un error de ruta, comprueba con `pwd` que estás en la carpeta del Paso 6.

## Límites reales

- Solo archivos regulares locales UTF-8, sin NUL, sin enlaces simbólicos en la ruta. No descarga páginas ni recorre proyectos todavía. Un HTML guardado como UTF-8 se trata como texto, sin interpretar DOM.
- Límites predeterminados: archivo de 64 MiB, máximo 20000 ventanas. La API permite configurar los límites dentro de los rangos documentados en el código. Un consumidor que acumule todos los textos en una lista perderá la ventaja de memoria.
- El búfer de entrada queda acotado a ventana + un byte; existen además objetos de texto y buffers de Python. No se ha medido RSS ni consumo térmico en este paso y no se promete una RAM total concreta.
- La comprobación final detecta cambios ordinarios de identidad, tamaño y tiempos; no ofrece una instantánea atómica contra un atacante concurrente. Solo aceptar como completa una lectura agotada sin excepción.
- El solapamiento puede duplicar evidencias y no garantiza dependencias entre funciones/archivos, contexto del modelo ni tokens suficientes. Correlación, deduplicación y presupuesto de tokens quedan para sus pasos previstos.
- Ninguna confianza se concede, ninguna regla se aprende y ningún zero-day se confirma.
