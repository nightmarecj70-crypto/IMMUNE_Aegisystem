# IMMUNE · Paso 38 · Política de recursos y medición

## Objetivo
Preparar la puerta de admisión de trabajo y medir un control ligero. No certificar ausencia de sobrecalentamiento ni dar por aprobadas48horas. El Paso36D sigue pendiente, al igual que ARM físico/móviles del37. La medición prolongada se pospone hasta la candidata final.

## Qué se construye
- `immune_local/resource_policy38.py`: Budget y AdmissionGate, sin acceso al sistema. Separa light y deep, admite un trabajo por instancia, impone separación entre arranques y pausa nuevos trabajos por presión. Un token evita liberaciones dobles o ajenas. Un exceso térmico crítico o de RSS queda enclavado: no se reanuda automáticamente.
- `resource_worker38.py`: auxiliar fijo de300análisis AST de una función aritmética; no ejecuta el código analizado. Espacio virtual128MiB por proceso, CPU1segundo blando/2duro y salida limitada. No crea procesos hijos, recibe muestras ni usa red.
- `immune_local/resource_lab38.py`: consulta MemAvailable y métricas del monitor, toma referencias idle/load y aplica la puerta antes de lanzar cada auxiliar. Plazo del auxiliar3segundos, sin reintento automático. Libera solo su token; si falla o se interrumpe, termina solo el Popen que creó. No señala otros procesos.
- `lab_resources38.py`: plan sin ejecución o medición explícita; guarda JSON/HTML privados con código/huellas, decisiones y muestras.
- `tests/test_master_resource38.py`:31pruebas, incluidas presión simulada, enfriamiento, intervalos, fallos y auxiliar real benigno.

## Presupuestos de laboratorio
| Parámetro | Valor |
|---|---:|
| Reserva MemAvailable antes de admitir |384MiB +128MiB del perfil virtual |
| Espacio virtual del auxiliar |128MiB |
| RSS pico del auxiliar, comprobado al terminar |96MiB |
| CPU propia que pausa nuevos trabajos |más de50% de un núcleo |
| Separación mínima de arranque |2segundos |
| Enfriamiento mínimo |5segundos |
| Pausa / reanudación / parada térmica |75 /65 /85°C |

Estos umbrales son ejemplos de política, no límites seguros del fabricante. RLIMIT_AS no limita RAM total ni reserva memoria del sistema. RSS se revisa tras el trabajo; la cota impuesta al proceso es de espacio virtual. La admisión no puede impedir que otro programa consuma memoria después de la lectura. La temperatura se revisa antes del siguiente trabajo, no regula ventiladores ni congela procesos ajenos. Cada auxiliar dura muy poco y tiene plazo3segundos. No hay cola de muestras: solo controles fijos.

CPU propia suma tiempo del monitor y de auxiliares completados por intervalo, sin dividir entre los núcleos. No mide CPU global ni todo el servicio. Se guardan por separado RSS muestreado del monitor y RSS pico de cada auxiliar; no se presentan como RAM total del equipo.

## Temperatura en VM y sensores
En esta primera entrega solo se usan para la puerta lecturas del driver Linux coretemp, cuya unidad se revisó. Los demás sensores quedan contabilizados como no revisados. No se presupone que todo temp*_input sea temperatura CPU: existen excepciones de unidades en hwmon. No se escribe en sysfs.

Sin lectura revisada, light puede continuar con memoria suficiente, pero deep queda diferido. Si ya hubo calor y después desaparece el sensor, no se considera enfriamiento. Una lectura del invitado no autentica la temperatura del host Windows. `host_temperature_validated` y `thermal_safety_validated` siguen false, incluso si termina el control. No se implementa aquí la toma de sensores Windows; requiere un flujo específico posterior.

## Cómo ejecutar/probar en Ubuntu
Descomprime en `~/proyectos/immune_maestro_paso38`; conserva versiones e informes anteriores. Sin sudo, sin instalar paquetes, sin Selenium ni venv obligatorio:

```bash
cd ~/proyectos/immune_maestro_paso38
python3 -m unittest discover -s tests -p test_master_resource38.py -v
python3 lab_resources38.py --run --seconds 10
```

Esperado:31pruebas y aproximadamente12segundos de medición (2de reposo+10de control). Se toma alrededor de una muestra por segundo. El arranque/importación y un trabajo en curso pueden añadir tiempo. El comando imprime un resumen y la ruta de JSON/HTML. Comparte ambos resultados.

Si no hay sensor revisado, un resultado normal es `short_scope_completed_temperature_unavailable`. Esto describe el control ligero, no validación térmica. También puede aparecer `short_scope_completed_sensor_scope_only`, que tampoco autentica la CPU física del host.

Plan sin trabajo, sensores ni escrituras:

```bash
python3 lab_resources38.py
```

No ejecutar ahora una medición larga. El argumento admite hasta3600segundos para un protocolo posterior, pero no hace una prueba de pila completa: seguiría siendo solo AST fijo. Las48horas se retomarán en la candidata final y después de resolver las interrupciones de36D.

## Pruebas realizadas
31pruebas nuevas y48regresiones del recolector anterior aprobadas:79en total. Sintaxis comprobada. Auxiliares reales propios: un primer control corto devolvió partial_measurements; una segunda comprobación de3segundos completó con temperatura no disponible, un auxiliar y sin errores/intervalos. La primera no se presenta como aprobada y no se ha confirmado la causa de su lectura parcial. La ejecución completa de la CLI como usuario sin privilegios queda para la VM, porque el entorno de desarrollo no permite cambiar grupos de usuario.

No se ejecutaron SLM, ClamAV, navegador ni servicio instalado en esta comprobación. Temperaturas altas, poca memoria y saturación CPU se probaron con datos simulados, sin calentar o agotar realmente el equipo.

## Análisis de fallos
- `blocked_no_jobs_admitted`: los requisitos no permitieron iniciar ningún control; no reducir umbrales para aparentar una aprobación.
- `partial_measurements`: falta alguna métrica obligatoria o un contador no fue coherente; conservar muestras y compartir el informe.
- `stopped_by_policy`: se observó una condición de parada; revisar stop_reasons. No repetir inmediatamente sin investigar.
- `failed_or_interrupted`: fallo del auxiliar, excepción o intervalo de observación; no equivale a malware.
- La ausencia de temperatura no se convierte en0°C ni en una garantía. Los motivos de admisión y diferimiento se conservan.

## Correcciones e integración pendiente
Se rechazan métricas no finitas, tokens ajenos, retroceso monotónico y presupuestos incoherentes. El enfriamiento tiene umbral de reanudación inferior al de pausa para evitar cambios repetidos de estado.

La puerta está aplicada a auxiliares de38, no a todas las rutas anteriores del núcleo. Para conectarla a SLM/ClamAV/sandbox se necesitan presupuestos específicos, cola y pruebas por motor: no se cambia silenciosamente el flujo correcto existente. Tampoco se limita globalmente el número de instancias. No garantiza latencia universal, ausencia de fugas, consumo eléctrico ni protección comercial.

## Fuentes técnicas
- https://www.kernel.org/doc/html/latest/filesystems/proc.html — MemAvailable es una estimación de memoria disponible sin swapping.
- https://www.kernel.org/doc/html/latest/hwmon/sysfs-interface.html — atributos y excepciones de unidades.
- https://www.kernel.org/doc/html/latest/hwmon/coretemp.html — temperaturas coretemp en miligrados Celsius.
