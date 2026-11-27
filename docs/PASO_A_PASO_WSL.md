# Guía completa — SLM Paso 2

Esta prueba es por terminal. No abre localhost ni requiere la extensión Chrome. Usaremos un estado de laboratorio nuevo, conservando tu instalación y base anteriores.

## 1. Descargar y extraer

Descarga `immune_linux_slm_paso2.zip`. En PowerShell entra en Ubuntu:

```powershell
wsl -d Ubuntu
```

En Ubuntu crea la carpeta de proyectos y abre su explorador de Windows:

```bash
mkdir -p ~/proyectos
cd ~/proyectos
explorer.exe .
```

En esa ventana, copia el ZIP descargado a `proyectos`. Regresa a Ubuntu y extrae con Python; se negará a sobrescribir una carpeta existente:

```bash
cd ~/proyectos
python3 - <<'PY'
from pathlib import Path
import zipfile
root=Path.home()/'proyectos'
archive=root/'immune_linux_slm_paso2.zip'
target=root/'immune_linux_slm_paso2'
if not archive.is_file():
    raise SystemExit('Copia primero immune_linux_slm_paso2.zip a la ventana de proyectos.')
if target.exists():
    raise SystemExit('La carpeta ya existe. No se ha sobrescrito; si ya extrajiste esta entrega, continúa en el punto 2.')
with zipfile.ZipFile(archive) as z:
    for info in z.infolist():
        path=Path(info.filename)
        if path.is_absolute() or '..' in path.parts or not path.parts or path.parts[0]!=target.name:
            raise SystemExit('Contenido inesperado en ZIP')
    z.extractall(root)
print('Extraído:',target)
PY
```

## 2. Compilar la herramienta por lotes

Usa el repositorio que ya compilaste. No ejecutes git pull ni vuelvas a descargar los pesos:

```bash
cd ~/proyectos/immune-tools/llama.cpp
cmake --build build --target llama-completion -j 2
./build/bin/llama-completion --version
```

Es normal que tarde. Espera a que vuelva el prompt. Si `cd` falla, detente: no ejecutes el resto desde otra carpeta. Si el target no existe o hay un error de compilación, comparte ese mensaje exacto.

IMMUNE ahora usa llama-completion, no la interfaz conversacional llama-cli. Ambos pertenecen al mismo proyecto. La clave histórica del archivo de configuración continúa llamándose `llama_cli`, pero su valor debe apuntar a `llama-completion`.

## 3. Activar el entorno de la entrega

```bash
cd ~/proyectos/immune_linux_slm_paso2
python3 -m venv venv
source venv/bin/activate
python -m unittest discover -s tests -v
```

No hay dependencias pip nuevas. Esperamos 53 pruebas y cero fallos; ClamAV se omite salvo que lo solicites. Otra omisión puede corresponder al sandbox de tu entorno: no equivale a haberlo probado.

Opcional, si quieres repetir el motor antivirus real ya instalado y actualizado:

```bash
IMMUNE_TEST_CLAMAV=1 python -m unittest discover -s tests -v
```

## 4. Reutilizar y verificar el modelo

```bash
python configure_slm.py
```

Busca exactamente:

- Motor: `~/proyectos/immune-tools/llama.cpp/build/bin/llama-completion`
- Modelo: `~/proyectos/immune-models/qwen-coder-1.5b-q4.gguf`

Comprueba el SHA-256 que reportó tu ejecución: `cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046`.

Escribe `examples/slm_config.local.json`, con dos hilos, límite de memoria virtual de 4096 MiB y plazo de 300 segundos. No descarga nada. Si dice que el archivo de configuración ya existe porque repetiste este paso, no lo borres: si ya se creó correctamente, continúa. Ante huella diferente, detente y comparte el error.

Si instalaste las cosas en otras carpetas, el script admite `--engine RUTA_ABSOLUTA --model RUTA_ABSOLUTA`. Usa tus rutas reales; no escribas literalmente esos marcadores.

## 5. Inicializar el laboratorio

Ejecuta desde la carpeta de esta entrega, con venv activo:

```bash
python immune.py --state ./estado_prueba_slm init
python immune.py --state ./estado_prueba_slm status
```

Comprueba `sandbox.available: true`. Si es false, copia el campo `detail` antes de seguir: no quitaremos el sandbox para hacer funcionar el modelo. `root_resistant: false` es un límite conocido, no una avería.

La ubicación `--state` va ANTES del subcomando. Se usa la misma en todas las órdenes; no modifica `~/.local/share/immune-local`.

## 6. Enviar un fragmento y ejecutar el modelo

```bash
python immune.py --state ./estado_prueba_slm scan examples/code_sample.txt --kind code --deep
python immune.py --state ./estado_prueba_slm worker --once --config examples/slm_config.local.json
python immune.py --state ./estado_prueba_slm jobs --latest
python immune.py --state ./estado_prueba_slm hypotheses --latest
```

La primera orden debe poner el trabajo en cola. La segunda ocupa esta terminal mientras procesa un trabajo: espera hasta que vuelva el prompt. Puede tardar varios minutos en CPU. No pegues más órdenes si sigue trabajando. Si necesitas otra terminal, abre otra Ubuntu, entra en esta misma carpeta y activa `source venv/bin/activate`.

El resultado admisible tiene JSON breve. Si el modelo decide `review` y su evidencia es literal y válida:

- `status: candidate`
- `response_format_valid: true`
- `review.findings`: hasta dos hallazgos, con `line`, `quote`, `risk`, `condition`
- `active_rules_changed: false`, `zero_day_confirmed: false`
- Hipótesis `pending_review`.

Otros resultados se deben leer literalmente:

| Estado | Significado |
|---|---|
| completed_no_finding | JSON válido sin hallazgo; NO garantiza seguridad |
| inconclusive | El modelo declara contexto insuficiente |
| invalid_output | Respuesta rota, cita inválida o contrato incumplido; NO aceptada como hipótesis |
| error | Falló ejecución, aislamiento, memoria, tiempo o configuración |
| unavailable | No se configuró modelo |

Si no hubo candidate, `hypotheses --latest` puede mostrar `[]` o una hipótesis anterior. Usa `job_id` para relacionarla con el trabajo que acabas de ejecutar. No consideres una hipótesis antigua como resultado nuevo.

## 7. Comparar filtro y modelo

Solo después de que el análisis individual termine sin error operativo:

```bash
python lab_slm_compare.py --config examples/slm_config.local.json
```

Procesa S01–S04 (riesgos ficticios para revisión) y C01–C04 (controles). Nunca ejecuta esos fragmentos. Hace ocho inferencias secuenciales; con tu CPU puede tardar varios minutos y hasta unos 40 minutos si todas consumen el límite de 300 segundos.

El reporte muestra:

- `static_all`: filtro estático en los ocho casos.
- `static_paired` y `slm_paired`: comparación sobre exactamente los casos con salida válida y concluyente.
- `hybrid_union_paired`: simulación de combinar las señales de ambos.
- `comparable_cases`, `unscored`: cobertura efectiva y casos que no se pudieron puntuar.
- `details`: hallazgos y duración por caso.

`tp`: señal en caso marcado para revisión; `fp`: señal en control; `tn`: control sin señal; `fn`: omisión. Las etiquetas son del laboratorio. No damos por conocidos los resultados del SLM: tu prueba los medirá.

El informe se guarda en `/tmp/immune-slm-comparison-.../report.json` y se imprime la ruta exacta. Cópialo a una carpeta persistente si deseas conservarlo tras reiniciar. La orden devuelve código 2 si no todos los casos son comparables. Incluso código 0 solo significa que todos tuvieron resultado puntuable, no que el modelo acertó.

Comparte el resumen `counts`, `comparable_cases` y `unscored`, junto con el resultado individual. Evaluaremos si aporta detecciones, agrega falsas alarmas y cuánto tarda. Este lote conocido no demuestra eficacia real ni capacidad de encontrar zero-days.

## 8. Cerrar y volver otro día

No queda un worker activo tras `--once`. Para salir del venv:

```bash
deactivate
```

Para continuar después:

```bash
cd ~/proyectos/immune_linux_slm_paso2
source venv/bin/activate
python immune.py --state ./estado_prueba_slm jobs --latest
```

No hace falta repetir extracción, compilación ni configuración cada vez.
