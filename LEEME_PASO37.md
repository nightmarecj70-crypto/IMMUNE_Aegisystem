# IMMUNE · Paso 37 · Preparación por plataforma

## Objetivo
Separar compatibilidad declarada, controles ejecutados y validación física. El código de Linux x86-64/ARM64 usa la arquitectura informada; ARM real sigue pendiente hasta ejecutar y revisar pruebas en ese equipo. No se reinicia el Paso36D ni se suman sus horas fallidas.

## Qué se construye y cómo se integra
- `immune_local/platform37.py`: contrato CapabilityPort y perfiles. El backend Linux permite probar capacidades; UnsupportedPort rechaza plataformas para las que no hay backend. Una capacidad disponible para probar no significa que pasó.
- `platform_worker37.py`: auxiliar propio con vida y recursos limitados. Analiza dos cadenas Python sin ejecutarlas; crea, escribe y reabre un Store nuevo y privado; hace un intercambio local socketpair dentro del mismo proceso. No modifica la base del usuario.
- `lab_platform37.py`: coordina el auxiliar, reutiliza el filtro seccomp existente, genera JSON/HTML privados y conserva pendientes. Por defecto solo imprime el plan. La prueba opcional de motores reutiliza el supervisor y la validación corregida de ClamAV; nunca acepta muestras arbitrarias.
- `tests/test_master_platform37.py`: puertas de ABI, autorización, falta/fallo de capacidades, motores de otra arquitectura y auxiliar fijo real. ARM usa dobles declarados en estas pruebas.

El socketpair comprueba una primitiva local, no la autenticación ni el protocolo del broker. El filtro verifica solo las denegaciones fijas de fork/exec. El sandbox completo solo se ejercita al solicitar motores. No se despliega otro servicio ni se modifica el instalado.

## Archivos y conservación
Este ZIP contiene el proyecto completo basado en36D R1. Los módulos anteriores del núcleo se conservan. El README de entrada y manifiesto se actualizan; los registros de versiones anteriores son históricos. La nueva evidencia vive en reports/platform37-...; los informes de tu VM anterior no se copian al ZIP.

## Cómo ejecutar/probar en Ubuntu (sin sudo)
Descomprime en `~/proyectos/immune_maestro_paso37`. Esta comprobación básica usa la biblioteca estándar; no necesita Selenium ni otro venv.

```bash
cd ~/proyectos/immune_maestro_paso37
pwd
python3 -m unittest discover -s tests -p test_master_platform37.py -v
python3 lab_platform37.py --run
```

Esperado:23pruebas y estado `x86_fixed_checks_passed_arm_pending` en tu VM x86-64. El estado del auxiliar seccomp debe ser passed. Comparte el resultado. Tiempo medido del auxiliar es corto; no requiere15–60minutos por obligación. Los tiempos anteriores eran presupuestos aproximados para validaciones más amplias.

Para ver solo el plan, sin auxiliares, escrituras ni motores:

```bash
python3 lab_platform37.py
```

### Motores locales opcionales (no necesarios para el primer resultado)
Después de aprobar la comprobación básica, si quieres medir los mismos controles ClamAV/sandbox/SLM en esta plataforma, con tus motores y firmas preparados:

```bash
python3 lab_platform37.py --run --run-engines --config ../immune_maestro_paso36/config36.local.json
```

Esto ejecuta únicamente controles fijos benignos, incluido EICAR como datos de análisis, y las cuatro copias benignas aisladas anteriores. No usa Firefox ni inicia48horas. Debe haber un ejecutable SLM local de la arquitectura actual. Una cabecera ELF compatible no garantiza dependencias o instrucciones CPU, por lo que la ejecución puede fallar y debe reportarse. Si no hay configuración/motor, no sustituirlo por un doble para aprobar.

### Linux ARM64 físico
Cuando dispongas de un equipo Linux ARM64, copia el código fuente y ejecuta primero las mismas23pruebas y el control básico con Python3.10+; necesita libseccomp para el filtro. Para motores completos, prepara binarios ARM64 nativos de las mismas dependencias y un perfil local GGUF. No copies el ejecutable x86 al ARM. No se incluye ningún binario compilado ni se descarga nada automáticamente. Comparte informes, modelos/huellas, versiones y datos del equipo sin información sensible.

El estado `reported_arm64_fixed_checks_passed_hardware_pending` indica ejecución bajo una ABI declarada ARM64, no autenticación física. QEMU, contenedores, VM y traducción no se excluyen automáticamente. Hace falta revisión del entorno y evidencia hardware adicional. No hay compilación ni prueba física ARM realizada en esta entrega.

## Pruebas ejecutadas en desarrollo
23pruebas nuevas y23regresiones del Paso21:46aprobadas. Sintaxis comprobada. El auxiliar real de AST/SQLite/socketpair pasó. Las pruebas ARM/móviles y de motores opcionales usan dobles. No se ejecutaron aquí motores reales, navegador, servicio instalado ni48horas.

## Análisis de fallos
- `unsupported_platform`: no hay backend admitido; no continuar con una sustitución silenciosa.
- `blocked_or_failed`: revisar errors y report.json o failure.json. Falta de libseccomp, timeout o motor de otra arquitectura no equivalen a aprobado.
- Durante desarrollo, una primera escritura de pruebas usó una ruta relativa duplicada; no se crearon y el descubrimiento dio0pruebas. Se corrigió la ruta y se verificaron23pruebas nuevas efectivas.
- La ejecución completa sin privilegios no pudo probarse aquí: runuser rechazó el cambio de grupos. No se relaja la prohibición de ejecutar el controlador como root. El usuario debe verificarlo en la VM.

## Correcciones y pendientes
Se bloquearon respuestas incompletas y afirmaciones numéricas que imitaban booleanos del filtro. Las funciones no implementadas en Android/iOS siguen unsupported. Los controles de plataforma no aprueban protección general, resistencia a root, temperatura ni comercialización. Los fallos e intervalos del Paso36D siguen pendientes; se retomarán antes de la prueba larga final.
