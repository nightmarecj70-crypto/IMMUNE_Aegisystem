# Validación del Paso maestro 5

## Pruebas ejecutadas

Linux con Python 3.12.14, contexto administrativo UID 0.

- 34 tests nuevos: OK.
- Suite completa de compatibilidad de la entrega: 401 descubiertos, 398 ejecutados correctamente y 3 omitidos.
- Omisiones: sandbox real no disponible aquí; ClamAV real opcional; observación real opcional. No se presentan como aprobadas.
- Shell de los dos wrappers: sintaxis comprobada con bash -n.
- Diagnóstico check y plan administrativo: ejecutados; no alteraron paquetes ni perfiles.
- Se creó y reutilizó realmente un entorno virtual temporal mediante prepare_environment; no se descargó pip.
- Los casos positivos completos de verify y las operaciones administrativas se validaron con dobles de comandos, no con apt ni el kernel real.

La suite completa se ejecutó para comprobar compatibilidad de los nuevos módulos y comandos; no se repitieron los laboratorios de carga sostenida ni inferencias SLM del Paso 4. En tu VM bastan las pruebas nuevas y verify para esta etapa; la suite general queda disponible de forma opcional.

## Fallos encontrados → correcciones

La primera prueba de verificación positiva falló: el doble de init devolvía éxito pero no creaba el estado que el núcleo real crea. El laboratorio no pudo crear setup_trials y quedó blocked. Se corrigió el doble para reproducir ese efecto de init. No se relajó el contrato del instalador ni se ocultó el fallo.

Durante la comprobación de perfiles se amplió el rechazo de flags unconfined para admitir variaciones de espacios en la sintaxis. El test cubre la variante espaciada y evita aceptar un perfil sin confinamiento por una coincidencia literal demasiado estrecha.

## Límites de esta validación

Se intentó preparar una ejecución como usuario sin privilegios en una carpeta temporal, pero el entorno rechazó la asignación de propietario con OSError EINVAL: no dispone del UID de ese usuario en su mapeo. Por ello NO se completó una instalación real integral como usuario normal aquí. No se desactivó la comprobación que rechaza preparar/verificar como root.

Los tests reales del entorno virtual se hicieron en temporales dentro del contexto disponible. Los tests administrativos usan datos y metadatos inyectados y no acreditan que tu kernel acepte un perfil concreto. La instalación de paquetes y la carga real del perfil quedan pendientes de tu VM solo si sus diagnósticos indican que son necesarias.

Tu verificación debe producir verified con todos los checks aprobados, usando las bases actuales y el sandbox de tu VM. Un checked o prepared no sustituye ese resultado. No hubo instalación de servicio, ejecución de SLM, borrado de archivos del usuario ni modificación de reglas activas.

## Evidencia incluida

- MAESTRO05_TESTS_NUEVOS.txt y MAESTRO05_TESTS_COMPLETOS.txt.
- MAESTRO05_PLAN_SISTEMA.json: operaciones fijas mostradas, no ejecutadas.
- MAESTRO05_DIAGNOSTICO_REFERENCIA/report.html y report.json: diagnóstico real de este entorno, que no representa tu VM.

El código correcto del núcleo, el analizador y los módulos previos se conservan. La evaluación no certifica eficacia comercial, zero-days ni resistencia a root.
