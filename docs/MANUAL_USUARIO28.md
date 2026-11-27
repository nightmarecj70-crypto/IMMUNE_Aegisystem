# Manual de usuario · Paso 28

## Objetivo y alcance
IMMUNE es un prototipo Linux local de laboratorio. Analiza entradas aportadas por el usuario. No se instala como antivirus residente ni vigila automáticamente navegación. Conserva las tres metas del proyecto como objetivos de desarrollo; la evidencia no demuestra protección universal.

## Archivos y preparación · Ubuntu dentro de Hyper-V
Extrae el ZIP en ~/proyectos. Conserva carpetas anteriores e informes. No incluye modelos, motores compilados, entornos venv, estado privado o configuraciones locales.
```bash
cd ~/proyectos/immune_maestro_paso28
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso28.sh
python package_immune.py
```
Si falta venv, instalar python3-venv en Ubuntu. No ejecutar estas órdenes en PowerShell ni con sudo. El verificador no instala dependencias ni modifica servicios. Resultado esperado: verified_listed_files, errors: [], delivery_record.status: record_consistent. Solo comprueba integridad contra un manifiesto local; no autentica al proveedor ni certifica protección.

## Primera ejecución opcional del núcleo
Solo si necesitas un estado nuevo en esta carpeta:
```bash
python immune.py --state estado_manual28 init
python immune.py --state estado_manual28 status
python immune.py --state estado_manual28 review-code examples/code_sample.txt
```
No reutiliza ni migra tu estado anterior. status describe disponibilidad actual; unavailable no significa aprobación. review-code analiza Python hasta 12000 bytes, sin ejecutar fragmentos. Señal solicita revisión; ausencia de señal no significa seguro. Para lotes consulta `python batch_immune.py --help` y la guía del Paso 7: ventanas pueden perder importaciones y contexto. Todas las herramientas de laboratorio tienen --help; conserva sus informes.

## SLM, ClamAV y sandbox
SLM requiere tu motor, modelo y configuración locales. El paquete no los descarga ni garantiza que caben en RAM. Revisa rutas antes de copiar configuraciones. candidate es hipótesis no verificada: no zero-day confirmado ni regla automática. Consulta las guías de pasos 8 y 10.
ClamAV depende del motor y bases locales. EICAR/control comprueban firmas concretas, no infección ni eficacia general. no_match no confirma seguridad. Paso 16 retiene una copia, no bloquea ni elimina el original. No realizar eliminación de muestras como parte de esta guía.
Bubblewrap comparte kernel. Los ensayos solo autorizan copias benignas en contexto mínimo. Nunca ejecutar malware real. Ausencia de eventos durante cinco segundos no confirma falso positivo ni habilita confianza automáticamente.

## Alertas y confianza
Paso 15 revisa HTML aportado y permite lectura de texto offline aislado. No abre un sitio activo ni intercepta navegación. URL declarada no autentica el origen. Paso 18 recuerda aprobaciones de snapshots con huella y caducidad; no reputación universal del dominio. Filtros se revisan de nuevo; no se añaden dominios automáticamente.

## Conservación y cambio de versión
No copiar código encima de un ensayo activo. Usa otra carpeta por paso. No repetir las 48 horas solo por esta entrega documental. Si un ensayo sigue activo, usa su comando stop y consulta hasta cancelled. No terminar procesos ajenos. El ensayo registrado del Paso 26 ya terminó y no requiere parada.
Conserva JSON/HTML, predicciones, etiquetas y muestras públicas del banco externo. Para revertir, vuelve a la carpeta anterior; no borrar bases o informes. No hay migración automática ni servicio instalado por verificar el paquete. Configurar modelos o motores requiere las guías correspondientes.

## Análisis de fallos y correcciones
python no encontrada: activar venv o usar python3. tests no importable: entrar en carpeta que contiene tests. Integridad failed: conservar errors y comparar con la copia original; no regenerar huellas para esconder cambios. Faltantes o cambios impiden aprobación. Enlaces simbólicos se rechazan.
Sandbox unavailable: revisar diagnóstico y guía AppArmor del Paso 5; no desactivar AppArmor globalmente. SLM invalid_output: conservar diagnóstico y no aceptar resultado inválido. Esta entrega no corrige ni recalibra el motor.
