# Paso 8 — guía en Ubuntu/WSL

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

Descarga immune_linux_slm_paso8.zip y cópialo desde Descargas de Windows a la ventana de proyectos.

## 2. Extraer sin sobrescribir

```bash
cd ~/proyectos
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile
root=Path.cwd();target=root/'immune_linux_slm_paso8'
if target.exists():
    raise SystemExit('La carpeta ya existe. Si ya extrajiste esta entrega, continúa al punto 3; no se sobrescribió nada.')
with ZipFile(root/'immune_linux_slm_paso8.zip') as z:
    for item in z.infolist():
        path=Path(item.filename)
        if path.is_absolute() or '..' in path.parts or path.parts[0]!=target.name:
            raise SystemExit('ZIP inesperado')
    z.extractall(root)
print('Extraído:',target)
PY
```

Si falta el ZIP, comprueba el nombre y carpeta antes de continuar. Conserva el Paso 7 y sus informes.

## 3. Activar entorno y pruebas

Si aparece (venv) de otra entrega, primero ejecuta `deactivate`. Después:

```bash
cd ~/proyectos/immune_linux_slm_paso8
python3 -m venv venv
source venv/bin/activate
pwd
python -m unittest discover -s tests -v
```

pwd debe terminar en immune_linux_slm_paso8. Esperamos Ran 195 tests y OK, posiblemente con omisiones. FAILED se debe revisar antes de continuar. No necesitas instalar paquetes, compilar el motor ni copiar los pesos para esta evaluación.

## 4. Ejecutar la referencia previa a VM

```bash
python lab_vm_baseline.py
```

El programa verifica cuatro hashes y analiza dos conjuntos por separado. No ejecuta el código contenido en las muestras y no carga el modelo. No necesita ClamAV, pesos ni internet para esta evaluación.

Resultado esperado del lote conocido: señales en 8/8 casos review, B06 sigue siendo falsa alarma, 7 casos parciales.

Resultado esperado del lote nuevo:

- 24 casos: 10 review, 10 control y 4 ambiguous.
- Señales en 6/10 review. Sin señal: V05, V06, V07 y V08.
- V07 y V08 son omisiones sin aviso de cobertura parcial.
- Señales en 3/10 controles: K03, K09 y K10. K10 tiene cobertura parcial.
- 11 casos parciales. Solo 11 casos entran en counts_conclusive_only: tp=4, fp=2, tn=3, fn=2.
- Las 3 falsas alarmas de todos los controles y las 2 del recuento sin límites declarados usan denominadores distintos. Ninguna se oculta.
- analyzer_changed, slm_run, samples_executed, active_rules_changed y zero_day_confirmed deben ser false.

Estos errores son resultados del experimento. No cambies etiquetas ni el manifiesto para conseguir un informe positivo. Si aparece un traceback o error de integridad, sí debemos revisarlo.

## 5. Abrir en Chrome

```bash
explorer.exe reports
```

En la ventana abierta entra a la carpeta **pre-vm-...** recién creada y abre **report.html** con Chrome. La terminal imprime la ruta exacta. Verás un bloque de 20 casos conocidos y otro de 24 nuevos. No necesitas iniciar servidor HTTP, extensión ni usar token.

El archivo report.json contiene operaciones, líneas, límites, hashes y versión de Python. Cada ejecución crea otra carpeta y conserva la anterior.

## 6. Qué compartir y siguiente actividad

Comparte el resumen de unittest y la sección groups.new_project_cases del informe. Si la suite termina en OK y el informe se genera, cerramos este paso de preparación y comenzamos la **VM Linux con pruebas benignas**, documentadas en VM_PLAN.md. Los errores de detección descritos no obligan a otra serie de pasos antes de la VM: se llevan al laboratorio como límites conocidos.

No copies entornos venv entre WSL y la VM. Crea un entorno nuevo dentro de cada sistema. Conserva este ZIP y el report.json de WSL para compararlos con la misma entrega en la VM.
