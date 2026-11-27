# IMMUNE · Corrección36D R1

## Objetivo
Evitar que una actualización de firmas entre dos análisis benignos detenga inmediatamente la validación. No relajar requisitos ni ocultar errores.

## Qué se construye
La validación permite dos intentos como máximo (cuatro análisis). Solo repite si control y EICAR dieron el resultado esperado, pero las versiones o los metadatos de la base cambiaron. Espera2segundos antes del segundo intento. Si ese intento es estable, pasa; si vuelve a cambiar, permanece inconcluso. Errores, firmas caducadas, ausencia del motor y resultados inesperados no reciben este reintento. FreshClam continúa funcionando. No se ejecutan muestras ni se borran originales.

El informe JSON y HTML incluye attempts, attempt_count y retry_performed, con evidencia de cada intento. cases y database_before/after describen el último intento. elapsed_seconds abarca todos. Se compara versión declarada y metadatos del directorio habitual de Ubuntu: no es instantánea atómica ni autenticación independiente de la base.

El supervisor registra gap_events con segundos entre observaciones y fase. El umbral sigue siendo20segundos y los intervalos siguen bloqueando la aprobación. No atribuye su causa a suspensión ni carga y no explica retroactivamente el intervalo anterior.

## Archivos
Código modificado: immune_local/clamav_validation.py y immune_local/scheduled_soak.py. Pruebas: test_master_clamav_validation.py, test_master_scheduled36d.py y el nuevo test_master_clamav_retry.py. Las demás piezas del núcleo se conservan.

## Cómo ejecutar en Ubuntu
Descomprime en ~/proyectos/immune_maestro_paso36d_r1, sin reemplazar la carpeta anterior. Los servicios instalados permanecen iguales. Mantén el actualizador de firmas activo. Usa el entorno virtual existente con Selenium:

```bash
cd ~/proyectos/immune_maestro_paso36d_r1
source ../immune_maestro_paso36b/venv/bin/activate
python -m unittest discover -s tests -p 'test_master_clamav*.py' -v
python -m unittest discover -s tests -p test_master_scheduled36d.py -v
python -m unittest discover -s tests -p test_master_integrated.py -v
python lab_clamav_validation.py --run
```

Esperado:27+9+23pruebas aprobadas; validación real passed. El caso normal requiere un intento; la actualización concurrente se prueba con dobles deterministas. No provoques ni fuerces actualizaciones para reproducirla.

Después del resultado real aprobado, inicia un piloto nuevo (el antiguo no aplica porque cambió el código):

```bash
python lab_scheduled36d.py start --config ../immune_maestro_paso36/config36.local.json
```

Consulta la ruta Trabajo con el comando impreso y comparte el informe final. No inicies48horas todavía. Sigue pendiente investigar el intervalo sin observación; una futura repetición debe usar evidencia nueva, sin sumar horas de los intentos fallidos. No cambies el reloj ni suspendas la VM.

## Pruebas realizadas en desarrollo
59pruebas pertinentes aprobadas; sintaxis comprobada. ClamAV se probó con dobles; la integración incluyó auxiliares sintéticos propios. No se ejecutó aquí ClamAV real, Firefox real combinado con los servicios de tu VM, ni48horas.

## Análisis de fallos y correcciones
La base28151cambió a28152entre control y EICAR; ambos dieron resultados esperados, pero el conjunto no era comparable. Ahora se conserva ese intento y se permite una repetición acotada. Los límites externos de los auxiliares se mantienen: una operación demasiado lenta aún puede ser detenida, no se amplían tiempos automáticamente. Un error de auditoría impide continuar. Las lecturas fallidas de metadatos no se consideran prueba de estabilidad.

Incidencia de desarrollo: una escritura inicial de la nueva prueba usó una ruta relativa duplicada y no creó el archivo. Se corrigió y se ejecutó la batería completa pertinente después. No se oculta ni se modifica la evidencia de los trabajos fallidos del operador.

No certifica seguridad general, protección comercial ni ausencia de fugas o sobrecalentamiento.
