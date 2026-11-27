# Paso 36D: piloto y ejecución programada

Objetivo: repetir controles reales ya disponibles, sin cambiar servicios instalados.

Se construye un supervisor separado: motores locales y AST, después Firefox loopback y consulta del broker. Pausa entre ciclos largos: 600 segundos desde el inicio del ciclo. Solo un supervisor por carpeta del proyecto. No usa malware real ni perfil personal. No modifica permisos de Firefox.

Archivos nuevos: lab_scheduled36d.py (arranque/consulta/parada), lab_cycle36d.py (un ciclo), immune_local/scheduled_soak.py (latidos, evidencia, puertas), tests/test_master_scheduled36d.py.

## Ejecutar en Ubuntu, sin sudo
Descomprime esta carpeta en ~/proyectos. Mantén la VM con 4 GB y los servicios del Paso32 activos. Cierra los servidores anteriores del laboratorio del puerto8765 antes de iniciar. No interactúes con el Firefox de prueba.

```bash
cd ~/proyectos/immune_maestro_paso36d
source ../immune_maestro_paso36b/venv/bin/activate
python -m unittest discover -s tests -p test_master_scheduled36d.py -v
python lab_scheduled36d.py start --config ../immune_maestro_paso36/config36.local.json
```

Usa la ruta Trabajo que se imprima:

```bash
python lab_scheduled36d.py status --job /RUTA/DEL/TRABAJO
```

El piloto solicita300segundos y termina el ciclo en curso antes de cerrar; puede tardar más. Requiere al menos dos ciclos aprobados. Espera short_scheduled_scope_completed, errors vacío y observation_gaps0. Si tarda tanto que solo completa un ciclo, insufficient_cycles mantiene la puerta cerrada: conserva el informe para revisar.

## Solo después del piloto aprobado

```bash
python lab_scheduled36d.py start --config ../immune_maestro_paso36/config36.local.json --hours 48 --pilot /RUTA/DEL/PILOTO
```

Se crea otro trabajo. Consulta su nueva ruta. Mantén host y VM sin suspensión/apagado, enchufados. No alteres el reloj, código o configuración. Puedes cerrar la terminal; apagar/guardar la VM interrumpe la prueba. Un latido antiguo no significa que el proceso siga vivo. Para parar cooperativamente:

```bash
python lab_scheduled36d.py stop --job /RUTA/DEL/TRABAJO
```

## Pruebas y fallos
8pruebas unitarias de clasificación y puerta del piloto aprobadas en desarrollo; comprobación sintáctica aprobada. No se ejecutaron aquí motores+Firefox+servicios reales ni48horas. Un primer intento de pruebas desde la carpeta superior falló por importación; se corrigió ejecutándolo desde la raíz del proyecto.

Errores del ciclo: leer cycle-XXXX/cycle.json y browser.log; errores de arranque: supervisor.log. No borrar evidencia ni relajar condiciones para aprobar. Dependencias, portal Snap y puerto pueden bloquear. La parada limita la limpieza al árbol propio; no reinicia servicios.

## Límites
Ciclos periódicos, no toda la pila bajo carga simultánea durante48horas. Consulta de broker no prueba recuperación de su ejecutor. RSS del árbol propio puede contar páginas compartidas dos veces y omitir procesos breves; no mide todo el host ni temperatura. Reportes privados locales, sin firma; presupuesto lógico300MiB entre ciclos, no cuota física. Dos proyectos copiados pueden competir por8765. Mantén solo una prueba activa. No valida seguridad general, auditoría externa, ARM/móviles ni comercialización.
