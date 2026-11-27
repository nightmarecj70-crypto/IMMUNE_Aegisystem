> Documento histórico de la edición 0.1.0. Para la entrega actual sigue README.md, PASO_A_PASO_WSL.md y VALIDACION_PASO2.md.

# IMMUNE Local — edición Linux en cuatro pasos, 0.1.0 (prueba SLM corregida)

**Prototipo separado** del Paso 20 anterior. Filtros rápidos + SQLite, revisión de HTML/código, cuarentena privada con ClamAV, conector SLM en segundo plano y servicio systemd. No garantiza detección universal ni identifica zero-days confirmados. La revisión web usa archivos HTML locales; no es una nueva extensión de Chrome.

## Objetivo → qué se construye → archivos

| Paso | Archivos | Función entregada |
|---|---|---|
| 1 | `storage.py`, `filters.py`, `engine.py` | Hash, reglas limitadas, confianza temporal por origen, auditoría y cola |
| 2 | `quarantine.py`, `clamav.py`, `runtime.py` | Revisión interactiva de copias HTML, aislamiento sin red, cuarentena/restauración y eliminación explícita del elemento retenido |
| 3 | `slm.py` | Conector llama.cpp local; límites; hipótesis pendientes, sin autoactivación |
| 4 | `cli.py`, `deploy/` | Panel CLI, protección básica de memoria, cuenta de servicio y reinicio controlado |

Los módulos están dentro de `immune_local/`. Lee `docs/ARQUITECTURA_Y_LIMITES.md` para las piezas, supuestos y trabajo pendiente.

## Cómo ejecutar/probar en Ubuntu/WSL

Entra en esta carpeta nueva. El núcleo requiere Python 3.10+ y no necesita paquetes pip:

```bash
python3 -m venv venv
source venv/bin/activate
python -m unittest discover -s tests -v
python immune.py init
python immune.py status
```

Dependencias opcionales del sistema (en Ubuntu, fuera de venv):

```bash
sudo apt update
sudo apt install clamav clamav-freshclam bubblewrap
```

Si freshclam ya está como servicio, no ejecutes otra instancia simultánea. La instalación y actualización requieren acceso al repositorio o paquetes transferidos localmente. No vuelvas a instalarlos si ya los tienes. WSL puede no permitir los namespaces del sandbox: `status` debe mostrar el fallo, nunca considerarlo aprobado. No necesitas instalar el servicio para las primeras pruebas.

### Paso 1: señales y confianza

```bash
python immune.py scan examples/legitimate.html --kind html --url https://course.invalid/
python immune.py scan examples/suspicious.html --kind html --url https://course.invalid/
python immune.py trust https://course.invalid/ --hours 24
python immune.py scan examples/suspicious.html --kind html --url https://course.invalid/
python immune.py revoke https://course.invalid/
```

Primero: `unknown` significa ausencia de señales en esta revisión. Después: `review`, con códigos de contraseña/formulario; aprobar el origen **no oculta esas señales**. Nada abre esos destinos ficticios.

### Paso 2: decisión e inspección aislada

```bash
python immune.py review-html examples/suspicious.html --url https://course.invalid/
```

Responde `s` para inspeccionar la copia de texto dentro del sandbox sin red; `N` cancela. No ejecuta el JavaScript del documento ni abre una web. Si falla el aislamiento, se informa y la prueba no se considera aprobada.

Analizar un archivo benigno con ClamAV:

```bash
python immune.py scan examples/legitimate.html --clamav
IMMUNE_TEST_CLAMAV=1 python -m unittest discover -s tests -v
```

La segunda orden incluye EICAR como bytes de prueba sin ejecutarlos. Para comprobar restauración con un control benigno:

```bash
cp examples/legitimate.html ~/.local/share/immune-local/inbox/control.html
python immune.py quarantine control.html
python immune.py inventory
```

Si ClamAV informa `no_match`, el control se devuelve al inbox. Ante error queda retenido; usa el ID mostrado con `python immune.py restore ID`. No uses malware real. `purge ID --confirm-id ID` es irreversible, exige una coincidencia retenida e íntegra; se prueba automáticamente solo con bytes ficticios y motor simulado. No lo necesitas para el recorrido inicial.

### Paso 3: trabajo profundo sin bloquear la terminal de usuario

```bash
python immune.py scan examples/code_sample.txt --kind code --deep
python immune.py jobs
python immune.py worker --once
python immune.py jobs
```

Sin modelo debe decir `unavailable`; eso comprueba un fallo explícito, **no IA funcionando**. Para una inferencia real sigue `docs/SLM_LOCAL.md`, luego usa:

```bash
python immune.py scan examples/code_sample.txt --kind code --deep
python immune.py worker --once --config examples/slm_config.local.json
python immune.py hypotheses
```

Para trabajar en segundo plano, mantén `python immune.py worker --config examples/slm_config.local.json` en la terminal B y envía análisis desde la terminal A. Ctrl+C termina el worker. Un trabajo interrumpido se marca al reiniciar. `prune` elimina historial terminado e hipótesis revisadas/rechazadas; no borra archivos de cuarentena.

### Paso 4: servicio opcional

La instalación usa una cuenta distinta; su base y sus trabajos son distintos a los del modo usuario. Primero lee `docs/SERVICIO_Y_VM.md`. Instala solo cuando decidas probarlo:

```bash
sudo bash deploy/install-service.sh
sudo systemctl --no-pager --full status immune-local.service
```

No hay compilación del núcleo Python. La compilación del motor opcional se explica en la guía SLM.

## Pruebas → fallos → correcciones

`docs/TEST_RESULTS.txt` conserva el resultado real de esta entrega. Hay pruebas con motor simulado y pruebas de sistema opcionales; nunca se suman como prueba de eficacia antivirus. `docs/VALIDACION.md` separa lo verificado de lo pendiente. Esta edición tiene su propia suite: no incorpora ni reemplaza las 907 pruebas del proyecto anterior.
