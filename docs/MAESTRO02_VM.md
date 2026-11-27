# Paso 2 · guía completa en la VM Ubuntu de Hyper-V

## 1. Descargar y extraer

Descarga `immune_maestro_paso02.zip` dentro de Ubuntu. En **Archivos → Descargas**,
selecciona **Extraer aquí**. Mueve la carpeta `immune_maestro_paso02` que contiene
`immune.py`, `lab_transfer_audit.py` y `tests` a **Carpeta personal → proyectos**.
Si aparecen dos carpetas anidadas, usa la interior con esos archivos.
Conserva `immune_maestro_paso01` y sus informes. No copies el venv ni estados
personales a esta entrega; se utilizará un estado de prueba nuevo cuando haga falta.

## 2. Abrir y preparar

En Ubuntu pulsa Ctrl+Alt+T:

```bash
cd ~/proyectos/immune_maestro_paso02
ls lab_transfer_audit.py tests/test_master_coverage.py
python3 -m venv venv
source venv/bin/activate
```

Si `ls` falla, corrige la carpeta antes de continuar. No hay paquetes Python
nuevos ni necesitas descargar otro modelo. Usa Python 3.10 o superior; la prueba
específica de except* requiere 3.11+ y se omite explícitamente en 3.10.

## 3. Ejecutar el paso

```bash
bash scripts/validar_paso02.sh
```

Primero se esperan `Ran 31 tests ... OK`; después aparece el informe JSON de
la comparación. Resultado esperado en este lote:

- `signal_transitions`: V05, V06, V07, V08.
- review con señal: 6/10 antes, 10/10 después.
- Controles señalados: K03, K09, K10 antes y después.
- Cobertura parcial: 11 casos antes y después.
- `samples_executed: false`, `slm_run: false`, `analyzer_changed: true`.

El resultado del análisis es una señal de revisión, no una confirmación de
malware. El comando termina con 0 si pudo completar y guardar la evaluación,
no porque todas las etiquetas se hayan clasificado correctamente.

## 4. Abrir el informe en Firefox

La terminal imprime una ruta como:
`.../reports/coverage-master02-XXXXXXXX/report.html`.

Abre **Archivos → proyectos → immune_maestro_paso02 → reports**, entra a la
carpeta impresa y abre `report.html` con Firefox. No necesitas servidor HTTP,
localhost ni token. Revisa la tabla completa de 24 casos y las notas.

El recuento `counts_conclusive_only` usa solo 11 casos sin límites declarados;
no debe confundirse con todos los 24. Por eso lista 2 FP, pero el recuento de
TODOS los controles registra 3: K10 conserva cobertura parcial. Los casos
ambiguos se muestran, pero no se convierten en aciertos ni errores por decisión automática.

## 5. Comprobar la integración con el comando real

Incluimos `examples/master02_review.txt`, texto que NO debes ejecutar como programa.
Contiene un fragmento os.system de revisión estática.

```bash
python immune.py --state ./estado_paso02 review-code examples/master02_review.txt
```

Esperado: dentro de `structure`, `status: review`, operación `os_system_review`,
`analyzer_version: master-02.0`, `safe: null`. SLM `not_run`.
Esto lee el archivo como texto; no ejecuta os.system.

Para comprobar también la caché, ejecuta el mismo comando dos veces:

```bash
python immune_layers.py --state ./estado_paso02 review-cached examples/master02_review.txt
python immune_layers.py --state ./estado_paso02 review-cached examples/master02_review.txt
```

Primera ejecución en un estado nuevo: `cache_hit: false`. Segunda: `true`.
Ambas deben conservar la señal `os_system_review`. Si repetiste la prueba antes,
la primera también puede ser hit: no borres el estado para alterar el resultado.

## 6. Regresión completa con las dependencias de tu VM

```bash
mkdir -p reports
set -o pipefail
IMMUNE_TEST_OBSERVATION=1 IMMUNE_TEST_CLAMAV=1 python -m unittest discover -s tests -v 2>&1 | tee reports/suite-paso02.txt
```

En Python 3.12 se esperan 286 pruebas y `OK`, sin omisiones, si ClamAV tiene bases
vigentes y el sandbox está disponible. No se ejecuta malware real ni el SLM.

```bash
grep -nE 'skipped|FAIL|ERROR|Ran |^OK' reports/suite-paso02.txt
```

Comparte ese resumen, `signal_transitions` y el resumen antes/después del informe.
Conserva el JSON, HTML y registro de pruebas. Ante error, copia el mensaje exacto.
