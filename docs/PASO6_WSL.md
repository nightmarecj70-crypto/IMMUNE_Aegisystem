# Paso 6 — Ubuntu/WSL y Chrome

## 1. Abrir Ubuntu y copiar ZIP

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

Descarga immune_linux_slm_paso6.zip y cópialo desde Descargas de Windows a esa ventana de proyectos. No lo copies dentro del Paso 5.

## 2. Extraer sin sobrescribir

```bash
cd ~/proyectos
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile
root=Path.cwd();target=root/'immune_linux_slm_paso6'
if target.exists():
    raise SystemExit('Carpeta existente; no se sobrescribe. Si ya extrajiste esta entrega, continúa al punto 3.')
with ZipFile(root/'immune_linux_slm_paso6.zip') as z:
    for entry in z.infolist():
        p=Path(entry.filename)
        if p.is_absolute() or '..' in p.parts or p.parts[0]!=target.name:
            raise SystemExit('ZIP inesperado')
    z.extractall(root)
print('Extraído:',target)
PY
```

Si no encuentra el ZIP, revisa el nombre y carpeta antes de continuar. Conserva el Paso 5 y sus informes.

## 3. Entorno y pruebas

Si aparece (venv) del proyecto anterior, ejecuta primero `deactivate`. Después:

```bash
cd ~/proyectos/immune_linux_slm_paso6
python3 -m venv venv
source venv/bin/activate
pwd
python -m unittest discover -s tests -v
```

pwd debe terminar en immune_linux_slm_paso6. Esperamos Ran 156 tests y OK, con posibles omisiones. Si aparece FAILED, compártelo antes de continuar. No necesitas pip, recompilar llama.cpp ni descargar pesos.

## 4. Comparar versiones

```bash
python lab_branch_progress.py
```

Debe mostrar:

- before.review_cases_with_any_signal: 5/8.
- after.review_cases_with_any_signal: 7/8.
- signals_with_partial_coverage: de 0 a 2.
- partial_cases: 7 antes y después.
- counts_conclusive_only: tp5/fp1/tn5/fn0, SIN cambios.
- transitions: solo P05 y P06; signal pasa a true y partial permanece true.

La tabla binaria no cambia porque los dos nuevos hallazgos todavía tienen cobertura parcial. No significa que el programa no haya mejorado ni que detecte ocho de ocho. P07 sigue pendiente, B06 sigue alertando y no se ejecuta el modelo.

Esta orden incluye la copia anterior; no necesita localizar un reporte temporal ni copiar bases de datos. Generar un informe con código de salida cero no demuestra protección real.

## 5. Abrir en Chrome

```bash
explorer.exe reports
```

Entra a la carpeta branches-... recién creada y abre report.html con Chrome. La terminal imprime la ruta exacta. No necesitas localhost, extensión ni token. El informe incluye la comparación, las dos transiciones y las métricas de parcialidad.

before.json y after.json conservan los resultados completos; comparison.json conserva el resumen. Los motivos se muestran como históricos porque pertenecen al lote congelado. Los archivos permanecen dentro del proyecto, fuera de /tmp.

## 6. Qué compartir

Comparte el resumen de las 156 pruebas y before, after, transitions. No hace falta ninguna inferencia del SLM para validar este paso.
