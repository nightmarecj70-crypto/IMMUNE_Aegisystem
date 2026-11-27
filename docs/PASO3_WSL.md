# Paso a paso en Windows + WSL Ubuntu

## 1. Abrir Ubuntu

Si estás en PowerShell:

```powershell
wsl -d Ubuntu
```

En Ubuntu:

```bash
mkdir -p ~/proyectos
cd ~/proyectos
explorer.exe .
```

Descarga immune_linux_slm_paso3.zip y cópialo desde Descargas de Windows a la carpeta proyectos que acabas de abrir. No lo copies dentro de la carpeta Paso 2.

## 2. Extraer sin sobrescribir otra entrega

```bash
cd ~/proyectos
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile
root=Path.cwd()
archive=root/'immune_linux_slm_paso3.zip'
if (root/'immune_linux_slm_paso3').exists():
    raise SystemExit('La carpeta ya existe. Si ya extrajiste este ZIP, continúa al punto 3.')
with ZipFile(archive) as z:
    for item in z.infolist():
        parts=Path(item.filename)
        if parts.is_absolute() or '..' in parts.parts or parts.parts[0]!='immune_linux_slm_paso3':
            raise SystemExit('Contenido de ZIP inesperado')
    z.extractall(root)
print('Extraído correctamente')
PY
```

Si falla por archivo inexistente, comprueba el nombre y la carpeta donde copiaste el ZIP. No continúes desde otra carpeta.

## 3. Activar entorno nuevo

Si tu terminal tiene `(venv)` al principio, ejecuta primero `deactivate`. Después:

```bash
cd ~/proyectos/immune_linux_slm_paso3
python3 -m venv venv
source venv/bin/activate
pwd
python -m unittest discover -s tests -v
```

pwd debe terminar en immune_linux_slm_paso3. Esperamos Ran 90 tests y OK, con posibles omisiones por ClamAV o sandbox. FAILED requiere revisar el error antes de continuar. El núcleo no necesita paquetes pip adicionales.

## 4. Primera comparación: sin cargar la IA

```bash
python lab_code_precision.py
```

Ejecuta los 16 ejemplos como texto. Esperamos para `structure`, tanto en regression como en additional: tp4, fp0, tn4, fn0. `slm_raw.scored` será cero porque esta orden no carga el modelo. Eso es intencional, no un fallo. Estos resultados solo corresponden a ejemplos sintéticos del proyecto.

## 5. Configurar modelo existente

```bash
python configure_slm.py
```

Reutiliza ~/proyectos/immune-tools/llama.cpp/build/bin/llama-completion y ~/proyectos/immune-models/qwen-coder-1.5b-q4.gguf. No descarga nada. La huella debe coincidir. Si ya existe la configuración porque repetiste este paso correctamente, continúa. No recompiles el motor ni copies el parche del Paso 2: el cierre del motor ya está corregido aquí.

```bash
python immune.py --state ./estado_paso3 init
python immune.py --state ./estado_paso3 status
```

Debe aparecer sandbox.available true. Si es false, comparte detail. Esta base es distinta a la anterior; no se borra historial.

## 6. Revisar el fragmento con la nueva ruta

Primero estructura sola:

```bash
python immune.py --state ./estado_paso3 review-code examples/code_sample.txt
```

Después modelo y evidencia:

```bash
python immune.py --state ./estado_paso3 review-code examples/code_sample.txt --deep --config examples/slm_config.local.json
```

Esta orden ocupa la terminal hasta terminar y no necesita worker. Puede tardar varios minutos. No ejecuta el fragmento ni abre Chrome. Verás structure, slm y evidence. Si el modelo vuelve a citar la definición de función, evidence será unverified; si cita la llamada real eval puede ser operation_matched. Ninguno confirma un zero-day. Esta ruta imprime resultados, no crea hipótesis persistidas en la base.

## 7. Comparar el SLM sobre los ocho casos originales

```bash
python lab_code_precision.py --dataset regression --config examples/slm_config.local.json
```

Hace ocho inferencias secuenciales. Espera a que vuelva el prompt. Comparte groups.regression y la ruta del informe. Es posible que S03/S04 sigan fallando su validación literal: esta entrega no cambia el modelo ni altera automáticamente las citas.

Un unverified NO es un control correcto. Mira scored y unscored para no confundir menos casos puntuados con mejor precisión. La condición de retorno 2 indica algún resultado SLM no puntuable, no necesariamente que se cayó el script. El JSON explica cada caso.

## 8. Casos adicionales

Tras revisar los resultados originales:

```bash
python lab_code_precision.py --dataset additional --config examples/slm_config.local.json
```

Otras ocho inferencias. No son una validación externa. Para ejecutar ambas en una sola orden, omite --dataset (16 inferencias). El límite es 300 segundos por inferencia; las 16 podrían tardar hasta unos 80 minutos si todas agotan el límite. Ctrl+C interrumpe el laboratorio; puede perder el informe de la corrida parcial, pues se escribe al final.

El informe completo queda en la carpeta /tmp/immune-code-precision-... impresa por el programa. Contiene extractos de código, hallazgos, estados y tiempos de estos ejemplos ficticios; guárdalo fuera de /tmp si deseas conservarlo tras reiniciar.

## 9. Qué no hacer todavía

No usar malware real ni activar respuestas automáticas a partir del SLM. scan/worker siguen siendo las rutas anteriores: para esta evaluación utiliza review-code y lab_code_precision. La mejora por AST no demuestra que el modelo mejoró ni que IMMUNE detecta zero-days.
