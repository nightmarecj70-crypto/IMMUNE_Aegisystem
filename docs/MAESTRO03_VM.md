# Paso 3: guía completa para tu VM Ubuntu

Todo se hace en la VM Ubuntu de Hyper-V. Puedes conservar intacta la carpeta del Paso 2. No necesitas instalar Node ni cargar la extensión de Chrome para esta prueba.

## 1. Descargar y extraer

1. Descarga `immune_maestro_paso03.zip` desde esta conversación en el navegador de la VM.
2. Abre **Archivos**, entra en **Descargas** y haz clic derecho sobre el ZIP → **Extraer aquí**.
3. Busca la carpeta que contiene `immune.py`, `lab_ast_calibration.py`, `tests` e `immune_local`. Esa carpeta se llama `immune_maestro_paso03`. Si ves una carpeta exterior adicional, entra hasta encontrar esos archivos.
4. Abre tu carpeta personal → `proyectos`. Créala si no existe. Mueve allí la carpeta `immune_maestro_paso03` que contiene los archivos.
5. La ruta esperada es `/home/charls/proyectos/immune_maestro_paso03`. Los comandos usan `~` para funcionar con tu usuario.

## 2. Preparar la terminal

Abre una terminal con **Ctrl+Alt+T** y ejecuta una línea cada vez:

```bash
cd ~/proyectos/immune_maestro_paso03
pwd
ls immune.py lab_ast_calibration.py tests immune_local
```

`pwd` debe terminar en `/proyectos/immune_maestro_paso03`. Si `cd` falla, detente y revisa el paso 1: no ejecutes las pruebas desde otra carpeta.

```bash
python3 -m venv venv
source venv/bin/activate
python --version
```

Debes ver `(venv)` al principio de la terminal. No hay paquetes Python nuevos que instalar. Si Ubuntu dice que falta `venv`, ejecuta `sudo apt install python3-venv` y repite su creación. La contraseña de sudo es la del usuario de Ubuntu; al escribirla no aparecen caracteres.

## 3. Pruebas específicas y comparación

```bash
bash scripts/validar_paso03.sh
```

Esto ejecuta 33 tests nuevos y genera un informe. Espera `OK` y `regression_check: passed`. El criterio se refiere a la regresión del lote, no a protección antivirus certificada.

Resultados esperados del grupo `known`:

| Medida, contando también casos parciales | Paso 2 | Paso 3 |
|---|---:|---:|
| Casos de revisión con señal | 10/10 | 10/10 |
| Controles con señal | 3/10 | 1/10 |
| Casos con cobertura parcial | 11 | 11 |

`transitions` debe contener K09 y K10. K03 continúa en revisión. En el grupo `contrasts` hay 20 ejemplos sintéticos adicionales: 13 casos de revisión con señal y 7 controles sin señal después del cambio. Tampoco son una validación independiente.

## 4. Abrir el informe en el navegador de la VM

Al final aparece una ruta exacta, por ejemplo:

```text
/home/charls/proyectos/immune_maestro_paso03/reports/calibration-master03-XXXX/report.html
```

Copia **tu ruta real**, abre Firefox o Chrome de Ubuntu y escribe `file://` seguido de esa ruta en la barra de direcciones. También puedes ir a Archivos → proyectos → immune_maestro_paso03 → reports → carpeta recién creada y abrir `report.html` con el navegador.

No uses literalmente `XXXX`. Este informe es un archivo local; no requiere servidor HTTP ni token. Muestra ambas comparaciones, todos los casos y los límites. `report.json` contiene la evidencia completa.

## 5. Suite completa con tus motores reales

Como ya verificaste ClamAV y bubblewrap en esta VM, ejecuta:

```bash
IMMUNE_TEST_CLAMAV=1 IMMUNE_TEST_OBSERVATION=1 python -m unittest discover -s tests -v
```

Se deben descubrir 319 tests. Lo esperado en tu VM con los motores disponibles es `OK` sin omisiones. Si aparece `skipped`, copia el motivo: no equivale a ejecutar esa prueba. Si aparece `FAILED`, copia el fallo y detente antes de pasar al siguiente paso. No hace falta ejecutar `freshclam` manualmente mientras su servicio está actualizando las firmas.

## 6. Comprobar manualmente la integración activa

```bash
python immune.py --state estado_paso03 init
python immune.py --state estado_paso03 review-code examples/master03_control.txt
python immune.py --state estado_paso03 review-code examples/master03_review.txt
```

En el control debes ver `master-03.0`, operaciones vacías y `no_supported_signal`. En el ejemplo de revisión debe aparecer `dynamic_execution_review`. El SLM permanece `not_run`: no añadimos `--deep`. Ambos archivos se leen como texto y nunca se ejecutan.

`safe: null` y `zero_day_confirmed: false` son correctos. Una ausencia de señales no demuestra que el programa sea seguro. `scan` conserva los filtros rápidos del núcleo; `review-code` es la entrada del analizador AST calibrado.

## 7. Qué compartir para cerrar este paso

Envía el final de la suite completa, el resumen del grupo `known` y cualquier omisión o error. Puedes repetir el laboratorio: cada ejecución guarda su informe en una carpeta nueva. Para salir del entorno virtual, ejecuta `deactivate`.
