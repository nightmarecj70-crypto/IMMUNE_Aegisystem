# Paso 22 · CLI y panel local ligero

## Objetivo
Consultar informes y la arquitectura de la máquina con una interfaz local de solo lectura. No instalar un demonio ni convertir informes históricos en un estado de protección activo.

## Qué se construye
- `immune_local/local_panel.py`: lector acotado de report.json y servidor HTTP estándar de Python, sin dependencias web externas. Escucha exclusivamente en 127.0.0.1. La API exige una clave aleatoria por sesión, valida Host/Origin y no permite acciones POST.
- `ui_immune.py`: `status` consulta por terminal; `serve` abre el panel. No inicia ClamAV, SLM, sandbox ni navegación.
- `tests/test_master_panel.py`: 25 pruebas de lectura, límites, HTTP real local, autenticación y datos no confiables.
- `scripts/validar_paso22.sh`: ejecuta únicamente las nuevas pruebas.
- `examples/panel_demo_report.json`: ejemplo ficticio opcional, claramente identificado. No es evidencia de protección.

El resto del código Python del Paso 21 corregido se conserva byte por byte. El panel consulta como máximo 20 informes, recorre hasta 2000 entradas y seis niveles, y limita cada JSON a 256 KiB. Los informes excluidos o erróneos no se declaran aprobados. Los resúmenes no muestran los campos de citas del SLM ni el código fuente; los campos de resumen admitidos sí pueden contener datos del informe.

## Instalación en tu VM Ubuntu
1. Descarga el ZIP desde Ubuntu, extrae su carpeta completa en Carpeta personal → proyectos. Debe existir `~/proyectos/immune_maestro_paso22/ui_immune.py`.
2. Abre la terminal de Ubuntu:

```bash
cd ~/proyectos/immune_maestro_paso22
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso22.sh
```

Resultado esperado: 25 pruebas y OK. No uses sudo. No hace falta repetir suites de motores o sandbox sin cambios.

## Consultar tus informes reales del Paso 21
En esa misma terminal:

```bash
python ui_immune.py status --reports "$HOME/proyectos/immune_maestro_paso21_corregido/reports"
```

La salida debe contener `reports` con el informe del Paso 21. `read_only: true` describe el panel, no una protección activa. `environment` es la arquitectura actual; los valores dentro de cada informe son históricos.

## Abrir el panel en Firefox de la VM
1. Ejecuta:

```bash
python ui_immune.py serve --reports "$HOME/proyectos/immune_maestro_paso21_corregido/reports"
```

2. La terminal imprime `Panel: http://127.0.0.1:8766` y `Clave de esta sesión: ...`. Déjala abierta: es normal que no puedas escribir más órdenes allí mientras corre el servidor. Si necesitas órdenes, abre otra terminal y activa el venv allí.
3. En Firefox, dentro de Ubuntu VM, escribe exactamente `http://127.0.0.1:8766`. No abras esa dirección en Windows: su localhost es diferente.
4. Copia únicamente la clave que aparece después de los dos puntos, pégala en “Clave de esta sesión” y pulsa “Consultar”. No compartas la clave; cambia al reiniciar el panel y no se guarda en disco ni en la URL.
5. Debes ver una tarjeta “Entorno y límites” y otra para tu report.json del Paso 21. La interfaz debe mostrar sus valores `native_filter_verified`, junto con las limitaciones. No ofrece botones para aprobar confianza, borrar, ejecutar muestras ni iniciar análisis.
6. Prueba una clave incorrecta: debe mostrar “Clave incorrecta” sin los informes. Vuelve a pegar la correcta para consultar otra vez.
7. Ctrl+C en la terminal detiene el panel. Al actualizar el navegador, ya no debe responder la consulta.

## Demostración opcional si aún no tienes informes

```bash
mkdir -p reports/panel-demo
cp examples/panel_demo_report.json reports/panel-demo/report.json
python ui_immune.py serve --reports reports
```

La tarjeta debe decir `demo_only`. Este archivo es ficticio, no representa pruebas ejecutadas. No necesitas este ejemplo si ya tienes los informes reales del Paso 21.

## Fallos y correcciones
- Carpeta no existe: comprueba que el Paso 21 corregido esté en `~/proyectos/immune_maestro_paso21_corregido`. Usa la carpeta real donde quedaron sus informes como valor de `--reports`.
- Puerto ocupado: detén una instancia anterior con Ctrl+C o utiliza `--port 8767` y abre exactamente la nueva dirección impresa.
- Host no admitido: utiliza 127.0.0.1, no localhost ni la IP de red de la VM.
- Informe demasiado grande/JSON inválido: `read_errors` aumenta; no significa que el análisis haya fallado ni que el equipo sea seguro. El panel no modifica el archivo. Abre la evidencia original para revisarla.
- `No hay report.json`: la carpeta seleccionada no contiene informes con ese nombre. Puede haber evidencia con otro nombre que este panel no lista.

## Pruebas y límites reales
25 nuevas pruebas aprobadas en desarrollo, con solicitudes HTTP a un servidor real de loopback y archivos temporales ficticios. Control CLI real aprobado. No se realizaron pruebas visuales en un navegador durante esta entrega; compruébalas en tu VM con los pasos anteriores. No se midió RSS, consumo térmico ni ejecución continua: corresponden a pasos posteriores. Sin servicios externos ni recursos web externos.

La clave protege consultas frente a solicitudes sin autorización, no frente a root ni a otro proceso comprometido del mismo usuario. La comprobación de enlaces y lectura acotada no constituye una instantánea atómica frente a cambios concurrentes maliciosos de directorios. Los informes no tienen autoría autenticada. Este panel no completa navegación aislada, vigilancia antivirus continua, autoprotección del demonio ni soporte ARM real; esas brechas permanecen pendientes.
