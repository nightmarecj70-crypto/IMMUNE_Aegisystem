# Paso 7 — guía en Ubuntu/WSL

## 1. Abrir Ubuntu y copiar archivo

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

Descarga immune_linux_slm_paso7.zip y cópialo desde Descargas de Windows a la ventana de proyectos.

## 2. Extraer sin sobrescribir

```bash
cd ~/proyectos
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile
root=Path.cwd();target=root/'immune_linux_slm_paso7'
if target.exists():
    raise SystemExit('La carpeta ya existe. Si ya extrajiste esta entrega, continúa al punto 3; no se sobrescribió nada.')
with ZipFile(root/'immune_linux_slm_paso7.zip') as z:
    for item in z.infolist():
        path=Path(item.filename)
        if path.is_absolute() or '..' in path.parts or path.parts[0]!=target.name:
            raise SystemExit('ZIP inesperado')
    z.extractall(root)
print('Extraído:',target)
PY
```

Si falta el ZIP, comprueba el nombre y carpeta antes de continuar. Conserva el Paso 6 y sus informes.

## 3. Activar entorno y pruebas

Si aparece (venv) de otra entrega, primero ejecuta `deactivate`. Después:

```bash
cd ~/proyectos/immune_linux_slm_paso7
python3 -m venv venv
source venv/bin/activate
pwd
python -m unittest discover -s tests -v
```

pwd debe terminar en immune_linux_slm_paso7. Esperamos Ran 185 tests y OK, posiblemente con omisiones. FAILED se debe revisar antes de continuar. No necesitas instalar paquetes, compilar el motor ni copiar los pesos para esta evaluación.

## 4. Comparar Paso 6 y Paso 7

```bash
python lab_class_progress.py
```

Esperamos:

- before.review_cases_with_any_signal: 7/8.
- after.review_cases_with_any_signal: 8/8.
- signals_with_partial_coverage: de 2 a 3.
- partial_cases: 7 antes y después.
- counts_conclusive_only: tp5/fp1/tn5/fn0, sin cambios.
- transitions: solo P07. signal pasa a true; partial sigue true.

8/8 no demuestra protección de 100%: son ejemplos conocidos y tres de esas señales son parciales. B06 sigue alertando; no se resolvió completamente ningún flujo de ejecución ni despacho de métodos.

## 5. Informe visual

```bash
explorer.exe reports
```

Entra a la carpeta classes-... recién creada y abre report.html con Chrome. La terminal imprime su ruta exacta. No se necesita localhost, extensión ni token. before.json/after.json contienen detalles; comparison.json resume cambios. Los archivos se conservan dentro del proyecto.

## 6. Ver la evidencia de un método (opcional)

```bash
python immune.py --state ./estado_paso7 review-code examples/class_sample.txt
```

Debería mostrar una operación eval, contexto de clase/método y class_dispatch_not_resolved. safe será null y execution_confirmed false. No hay inferencia ni ejecución del fragmento.

## 7. Qué compartir

Comparte el resumen de las 185 pruebas y before, after, transitions. No hace falta volver a ejecutar el SLM. Las herramientas anteriores permanecen disponibles, pero la comparación de esta entrega es lab_class_progress.py.
