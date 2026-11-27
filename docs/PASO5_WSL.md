# Paso 5 — instrucciones completas en WSL

## 1. Ubuntu y archivo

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

Descarga immune_linux_slm_paso5.zip y cópialo desde Descargas de Windows a esa ventana de proyectos. No lo copies dentro del Paso 4.

## 2. Extraer en una carpeta nueva

```bash
cd ~/proyectos
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile
root=Path.cwd();target=root/'immune_linux_slm_paso5'
if target.exists():
    raise SystemExit('La carpeta ya existe; no se sobrescribe. Si ya extrajiste esta entrega, continúa al punto 3.')
with ZipFile(root/'immune_linux_slm_paso5.zip') as z:
    for entry in z.infolist():
        path=Path(entry.filename)
        if path.is_absolute() or '..' in path.parts or path.parts[0]!=target.name:
            raise SystemExit('ZIP inesperado')
    z.extractall(root)
print('Extraído:',target)
PY
```

Si dice que el ZIP no existe, comprueba su nombre y carpeta antes de continuar. Conserva las carpetas anteriores.

## 3. Preparar y probar

Si aparece (venv) del proyecto anterior, ejecuta primero `deactivate`. Luego:

```bash
cd ~/proyectos/immune_linux_slm_paso5
python3 -m venv venv
source venv/bin/activate
pwd
python -m unittest discover -s tests -v
```

pwd debe terminar en immune_linux_slm_paso5. Esperamos Ran 134 tests y OK, con posibles omisiones. Si aparece FAILED, comparte ese fallo antes de seguir. No necesitas paquetes pip nuevos.

## 4. Comparar ambas versiones

```bash
python lab_code_progress.py
```

La herramienta contiene el analizador anterior congelado. No necesitas localizar un informe temporal ni copiar tu base de datos. Compara los mismos veinte casos y mantiene las etiquetas. Esperamos:

| Campo | Before | After |
|---|---:|---:|
| tp | 4 | 5 |
| fp | 2 | 1 |
| tn | 4 | 5 |
| fn | 1 | 0 |
| partial_cases | 7 | 7 |
| review_cases_with_any_signal | 4/8 | 5/8 |

En transitions solo deberían aparecer P08 (ahora señal) y B05 (ahora sin señal). B06 sigue como falsa alarma del laboratorio. Los tiempos varían por computadora.

El comando finalizado no significa protección aprobada: todavía hay siete casos parciales, ejemplos ambiguos y una falsa alarma. No se cargó el modelo ni se ejecutaron muestras.

## 5. Verlo en Chrome

```bash
explorer.exe reports
```

Abre la carpeta progress-... recién creada y, dentro, report.html con Chrome. La terminal imprime su ruta exacta. El HTML muestra una tabla antes/después, las transiciones y el detalle actual. No hay servidor, localhost, extensión ni token.

before.json y after.json guardan el detalle; comparison.json contiene el resumen. Estos archivos permanecen en reports del proyecto, fuera de /tmp.

## 6. Qué compartir

Comparte el resumen de las 134 pruebas, before, after y transitions. No ejecutes inferencias del SLM para esta comparación: no se cambió el modelo.

## 7. Opcional: revisar un fragmento propio ficticio

```bash
python immune.py --state ./estado_paso5 review-code examples/code_sample.txt
```

Usa muestras benignas de texto. No introduzcas malware. La ausencia de señales no certifica seguridad. Las otras herramientas anteriores siguen disponibles, pero no son necesarias para validar este paso.
