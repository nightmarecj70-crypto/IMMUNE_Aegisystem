# IMMUNE · Plan maestro · Paso 17

## Objetivo
Complementar alertas ambiguas con evidencia externa limitada de una copia Python benigna autorizada. Conservar las señales, sus límites y la decisión humana. No inferir que una muestra es segura solo porque acabó sin eventos.

## Qué se construye
1. Leer una muestra regular de hasta 64 KiB, rechazar enlaces y verificar SHA-256 antes de analizar o ejecutar.
2. Mantener las señales textuales existentes y añadir el resultado del analizador AST activo `code_structure_current.py`. Ninguno ejecuta la muestra.
3. Sin autorización, entregar un plan sin invocar ClamAV ni sandbox.
4. Con autorización, analizar los mismos bytes con ClamAV. Firma, motor ausente, fallo, huella incompatible o salida incoherente bloquean la ejecución por este flujo. Una alerta heurística reconocida solo puede complementar la revisión de un programa **ya revisado como benigno y expresamente autorizado**, nunca disparar una ejecución automática de malware.
5. Para una alerta seleccionada, crear una copia privada y observarla con el perfil y traza del Paso 14. El auxiliar tiene un plazo máximo de cinco segundos; puede terminar antes. ClamAV, el sondeo del sandbox y la generación de informes agregan tiempo fuera de ese plazo.
6. Distinguir hechos: sin eventos seleccionados contra restricciones; intento contra la política observado; llamada contra la política que tuvo éxito; observación incompleta. Todos conservan `decision: retain_review`.

La ausencia de eventos **no confirma un falso positivo**. No libera archivos, no da confianza a dominios, no genera reglas y no confirma malware ni zero-days. No instala un antivirus residente. Este paso no implementa la liberación automática basada en cinco segundos de inactividad; alcanzar esa meta requiere evidencia adicional y una política evaluada por separado.

## Archivos
- `immune_local/ambiguity_review.py`: relaciona huella, filtros, AST, ClamAV y observador; valida la coherencia de la evidencia y conserva revisión.
- `lab_ambiguity_review.py`: laboratorio real con tres ejemplos benignos fijos, no recibe archivos arbitrarios por CLI.
- `tests/test_master_ambiguity_review.py`: dobles del escáner y observador, sin ejecutar muestras.
- `scripts/validar_paso17.sh`: solo pruebas nuevas.

Los módulos anteriores quedan intactos. No se necesita modelo SLM nuevo ni configuración de llama.cpp; este laboratorio no invoca el SLM. El módulo de revisión acepta llamadas internas autorizadas por huella, pero no se añade un detector que lance código automáticamente. Una firma de ClamAV no se detona aquí: el flujo de retención del Paso 16 permanece disponible por separado.

## Instalar en la VM Ubuntu
1. Descarga el ZIP dentro de la VM.
2. Abre Archivos → Descargas → clic derecho al ZIP → Extraer aquí.
3. Mueve `immune_maestro_paso17` a `/home/charls/proyectos`.
4. Comprueba que dentro de esa carpeta están `lab_ambiguity_review.py`, `tests` e `immune_local`, sin una carpeta adicional anidada.
5. Abre Terminal. Ejecuta como usuario normal, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso17
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso17.sh
```

Esperado: `Ran 38 tests` y `OK`. Son pruebas con dobles, no una ejecución real del sandbox.

## Prueba 1 · Plan sin ejecutar copias

```bash
python lab_ambiguity_review.py
```

Esperado:
- Estado general `plan_only`.
- Tres casos, cada uno con `awaiting_authorization`.
- ClamAV `not_run`, `sandbox_attempted: false`.
- La señal textual `dynamic_code_execution` corresponde a `eval` en los ejemplos; no acredita intención maliciosa.

`measurement` identifica la ruta configurada con motores reales. En modo plan **no se han invocado**: revisa siempre `scan.status`, `sandbox_attempted` y el estado general.

## Prueba 2 · Copias benignas y observación real

```bash
python lab_ambiguity_review.py --execute-benign
```

Este comando autoriza solo las tres muestras conocidas que crea el propio laboratorio:

| Caso | Acción benigna fija | Observación esperada |
| --- | --- | --- |
| benign_math_alert | Evaluar el texto fijo `2 + 3` | `no_selected_boundary_event` |
| protected_write_denied | Intentar escribir el archivo ficticio protegido del sandbox | `policy_boundary_attempt_observed`, escritura denegada |
| network_denied | Intentar conexión al destino de documentación 192.0.2.1 dentro del espacio de red aislado | `policy_boundary_attempt_observed`, conexión denegada |

ClamAV debe quedar `no_match` para estos ejemplos. El comando puede tardar decenas de segundos por los análisis previos; no se ejecuta cada copia durante cinco segundos obligatorios.

Esperado global:
- `status: passed_own_fixtures`.
- `measurement: real_clamav_and_external_trace`.
- Tres `fixture_check_passed: true`.
- Cada resultado conserva `decision: retain_review` y `original_intact: true`.
- `automatically_released: false`, `false_positive_confirmed: false`, `trust_auto_added: false`, `active_rules_changed: false`.

Aunque sabemos cómo redactamos los controles, esa etiqueta de laboratorio no demuestra que la observación sirva para clasificar cualquier archivo ajeno. La decisión usa la traza externa seleccionada; stdout de la muestra no determina el resultado.

## Ver el informe
Al final se imprimen las rutas de `report.html` y `report.json` en `reports/ambiguity-master17-...`. Abre el HTML con doble clic desde Archivos. No necesita localhost. El informe escapa los datos y no carga scripts ni recursos remotos. Guarda los resultados para comparación.

## Pruebas y límites reales al entregar
- 38 pruebas nuevas aprobadas en el entorno de desarrollo.
- Plan sin ejecución verificado.
- Ruta real de ClamAV: bloqueada por motor ausente en ese entorno; no se intentó el sandbox. La integración real de este paso queda pendiente de tu VM.
- El ZIP conserva el código Python anterior sin cambios. No se repiten pruebas antiguas sin modificaciones.

## Fallos y correcciones
- `blocked_before_sandbox`: consulta `scan`. Una firma, error o motor ausente impide detonación por esta ruta. No sustituir por un resultado limpio.
- `observation_inconclusive`: puede faltar traza, haber timeout, filtro no confirmado, huella incompatible, copia modificada o eventos con formato inválido. No se libera ni aprueba la muestra.
- `profile_violation_observed`: una llamada seleccionada contra las restricciones tuvo éxito. No es una prueba aprobada; conserva informe y revisa el perfil antes de continuar.
- `original_changed_during_review`: la fuente cambió durante el flujo; la observación corresponde a la copia anterior, no autoriza el archivo nuevo.
- `not_validated`: uno o más ejemplos no produjeron la evidencia esperada. Comparte el JSON del caso; no desactives AppArmor, seccomp ni el espacio de red para forzar un aprobado.

Si ClamAV tiene bases antiguas, utiliza el procedimiento de FreshClam ya aplicado en la VM. No ejecutes IMMUNE con sudo. El sandbox comparte el kernel con Ubuntu y observa solo una selección de llamadas: no certifica aislamiento frente a vulnerabilidades del kernel ni es un entorno apto para malware real.
