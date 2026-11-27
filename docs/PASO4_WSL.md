# Paso 4 desde WSL

## 1. Copiar ZIP

En PowerShell, si aún no estás en Ubuntu:

```powershell
wsl -d Ubuntu
```

En Ubuntu:

```bash
mkdir -p ~/proyectos
cd ~/proyectos
explorer.exe .
```

Descarga immune_linux_slm_paso4.zip y cópialo desde Descargas de Windows a esa ventana de proyectos.

## 2. Extraer a una carpeta nueva

```bash
cd ~/proyectos
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile
root=Path.cwd();target=root/'immune_linux_slm_paso4'
if target.exists():
    raise SystemExit('Carpeta existente; no se sobrescribe. Si ya extrajiste esta entrega, sigue en el punto 3.')
with ZipFile(root/'immune_linux_slm_paso4.zip') as z:
    for item in z.infolist():
        path=Path(item.filename)
        if path.is_absolute() or '..' in path.parts or path.parts[0]!=target.name:
            raise SystemExit('ZIP inesperado')
    z.extractall(root)
print('Extraído:',target)
PY
```

Si el ZIP no se encuentra, verifica su nombre y dónde lo copiaste antes de continuar. No borres el Paso 3.

## 3. Entorno y pruebas

Si tienes `(venv)` activo del proyecto anterior, ejecuta `deactivate`. Después:

```bash
cd ~/proyectos/immune_linux_slm_paso4
python3 -m venv venv
source venv/bin/activate
pwd
python -m unittest discover -s tests -v
```

pwd debe terminar en immune_linux_slm_paso4. Esperamos Ran 110 tests y OK, con posibles omisiones por entorno. FAILED se debe revisar antes de continuar. No se necesitan paquetes pip ni pesos nuevos. Una prueba omitida no se considera verificada.

## 4. Evaluación

```bash
python lab_code_coverage.py
```

Termina rápidamente, sin cargar IA. El código de las muestras se analiza como texto y no se ejecuta. Esperamos:

- total 20
- scored_conclusive_labeled 11
- counts_conclusive_only: tp4, fp2, tn4, fn1
- partial_cases 7
- silent_misses: P08
- false_alarms: B05, B06
- review_cases_with_any_signal: 4 de 8
- slm_run false y active_rules_changed false.

Es correcto que el informe muestre errores del analizador. El código de salida cero solo significa que se generó la evaluación, NO que haya protección aprobada. El tiempo variará según el equipo.

## 5. Verlo en Chrome

```bash
explorer.exe reports
```

En la ventana abierta, entra a la carpeta coverage-... recién creada. Abre `report.html` con Chrome: clic derecho → Abrir con → Google Chrome. Si hay varias carpetas, usa la ruta exacta impresa por la terminal para identificar la corrida.

No necesitas localhost, servidor, extensión ni token. El archivo HTML no contiene JavaScript ni carga recursos de internet. Puede mostrar los textos del conjunto que proporciones: no compartas informes de muestras confidenciales.

El informe JSON y el HTML se guardan en reports dentro del proyecto, fuera de /tmp. Puedes cerrar la terminal y conservarlos.

## 6. Qué compartir

Comparte el resumen final de unittest y el objeto summary. No repitas inferencias del SLM: este paso mide los límites de AST, no mejora el modelo.

## 7. Casos propios (opcional)

Copia examples/coverage_cases_v1.json con otro nombre y edita la copia. Cada caso requiere id único, label (review, control o ambiguous), code y reason. Máximo 100 casos y 12000 bytes de código por caso. Usa únicamente fragmentos ficticios y etiqueta ANTES de mirar la respuesta.

Ejemplo de comando para una copia llamada mis_casos.json:

```bash
python lab_code_coverage.py --cases mis_casos.json
```

Las etiquetas son tu juicio, no verdad verificada. No subir malware ni ejecutar el contenido. La herramienta solo lee el texto y no acredita revisores, firmas ni procedencia externa.
