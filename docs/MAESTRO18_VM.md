# IMMUNE · Plan maestro · Paso 18

## Objetivo
Recordar una aprobación humana para un recurso HTML concreto, con huella, política y plazo. Evitar repetir el aviso de aprobación cuando todo coincide, manteniendo los filtros activos.

## Qué se construye
- Tabla SQLite `snapshot_trust18`, independiente de la confianza antigua por dominio.
- Clave: origen HTTPS exacto y hash del recurso (path y query). Otros recursos, subdominios o puertos no heredan aprobación.
- Contenido: SHA-256 del HTML; cualquier diferencia exige revisión. La comparación exacta puede avisar también ante cambios benignos de un sitio dinámico.
- Política: hash del módulo y filtros. Un cambio invalida la coincidencia anterior.
- Caducidad: de un segundo a 24 horas. Reloj del sistema; no promete resistencia a su manipulación. Si el reloj queda antes de la aprobación, no se suprime el aviso.
- Los filtros HTML/DOM y firmas hash locales se consultan en **cada** llamada. Señales nuevas impiden suprimir avisos incluso si coincide la aprobación.
- No se recuerda una aprobación sobre contenido que presenta señales actuales por este flujo. Siempre exige consentimiento explícito y SHA-256 correcto.
- Revocación explícita por recurso; capacidad de 1000 registros. Entradas vencidas se limpian al aprobar, no durante cada consulta. Las consultas no escriben contadores ni LRU.

No existe una lista integrada que apruebe Pinterest ni otros sitios famosos. La tabla guarda origen y hashes, no HTML ni la URL completa con parámetros. Un hash no garantiza anonimato de recursos predecibles. Los logs de aprobación contienen esos metadatos y plazo.

## Archivos
- `immune_local/snapshot_trust.py`: revisar, aprobar, revocar y consultar estadísticas.
- `lab_snapshot_trust.py`: HTML ficticio, reapertura de SQLite, cambios, señal, revocación y caducidad real.
- `tests/test_master_snapshot_trust.py`: pruebas nuevas con reloj inyectado, sin acceso a red.
- `scripts/validar_paso18.sh`: ejecuta solo estas pruebas.

El código anterior permanece intacto. No se adopta automáticamente la tabla antigua `trust` ni se modifica su comportamiento. Este módulo añade una API y laboratorio propios: todavía no se conecta a un monitor continuo de la extensión. No se ejecutan ClamAV, SLM, JavaScript ni navegador en este flujo. Los filtros locales no sustituyen el análisis antivirus; aprobar un snapshot no debe usarse para saltar otras capas.

## Preparar en Ubuntu VM
1. Descarga el ZIP en la VM.
2. Archivos → Descargas → clic derecho al ZIP → Extraer aquí.
3. Mueve la carpeta `immune_maestro_paso18` a `/home/charls/proyectos`.
4. Dentro de esa carpeta deben aparecer `lab_snapshot_trust.py`, `immune_local` y `tests`.
5. En Terminal ejecuta, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso18
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso18.sh
```

Esperado: `Ran 38 tests` y `OK`. Estas pruebas usan un reloj inyectado para comprobar límites sin esperas largas.

## Prueba 1 · Sin aprobación

```bash
python lab_snapshot_trust.py
```

Esperado: `plan_only`, `trust_status: not_approved`, `repeat_prompt_suppressed: false`. No registra ninguna aprobación.

## Prueba 2 · Aprobar solo el control ficticio del laboratorio

```bash
python lab_snapshot_trust.py --approve-reviewed
```

La opción expresa tu aprobación del HTML fijo de estudio y del origen ficticio `https://study.example.invalid/guide`. No se consulta ese dominio. No aprueba ningún sitio real.

Esperado: `passed_own_fixtures`, todos los valores de `checks` en `true`:

| Comprobación | Resultado esperado |
| --- | --- |
| Antes de aprobar | `not_approved` |
| Después de cerrar y reabrir SQLite | `approval_match`, aviso repetido suprimido |
| Contenido cambiado | `content_changed`, revisión |
| Solicitud de contraseña ficticia | `signals_detected`, aviso no suprimido |
| Otro recurso del mismo origen | `not_approved` |
| Después de revocar | `not_approved` |
| Después de vencer TTL | `expired`, aviso no suprimido |

Para demostrar caducidad sin esperar una hora, la última aprobación del laboratorio dura **un segundo** y el programa espera aproximadamente 1.1 segundos. Es una medición con el reloj real, no una simulación. La API tiene TTL predeterminado de una hora. Este resultado no demuestra estabilidad prolongada ni latencia inferior a 5 ms.

`decision: unknown` no significa seguro; `repeat_prompt_suppressed` se refiere solo a repetir la solicitud de aprobación, no a permitir navegación, ejecutar o descargar archivos.

## Ver informes
Abre Archivos → proyectos → immune_maestro_paso18 → reports → carpeta `snapshot-trust-master18-...` más reciente → `report.html`. También se imprime la ruta exacta de `report.json`. No necesita localhost. El HTML escapa los datos y no carga recursos remotos.

La base de cada corrida está en `state/immunesec.db` dentro de su carpeta de informes. Cada ejecución del laboratorio usa un estado nuevo; la persistencia se prueba cerrando y reabriendo la misma base dentro de esa corrida. La API permite reutilizar un Store persistente en una integración posterior.

## Pruebas reales de la entrega
- 38 pruebas nuevas aprobadas en el entorno de desarrollo.
- Laboratorio SQLite real con reapertura y siete comprobaciones aprobado.
- Caducidad y revocación verificadas; no hubo acceso a internet ni ejecución de muestras.
- La validación de este paquete en tu VM está pendiente de tus resultados.

## Fallos, límites y correcciones
- `content_changed`: puede ser un cambio benigno o relevante. No reaprobar automáticamente; revisar el nuevo contenido.
- `signals_detected`: conservar señales aunque el recurso estuviera aprobado. La memoria no las silencia.
- `policy_changed`: requiere otra revisión tras cambiar filtros o implementación.
- `expired` o `clock_before_approval`: no suprimir aviso. No manipular el reloj para forzar una coincidencia.
- `record_invalid`: metadatos incoherentes; no suprime el aviso. No se declara el snapshot seguro.
- URL HTTP, usuario/contraseña en URL, hash incorrecto, TTL inválido o datos fuera del límite: aprobación rechazada.
- Memoria llena: se rechaza una nueva aprobación; no se amplía indefinidamente ni se elimina contenido del usuario.

La caducidad no resiste un cambio de reloj que siga dentro del intervalo válido. SQLite y sus hashes tampoco autentican al operador ni resisten a otro proceso del mismo usuario o root. No hay monitor continuo: ataques o cambios solo se examinan cuando se aporta otro snapshot. Se conservan las metas del proyecto, pero no se declara terminada la protección de navegación.
