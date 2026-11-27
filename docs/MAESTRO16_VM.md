# IMMUNE · Paso 16 · Análisis y retención reversible

## Objetivo
Conectar la decisión de ClamAV y las señales existentes a una retención reversible de **copias**. No se ejecutan muestras ni se eliminan originales. La navegación real aislada del Paso 15 sigue pendiente.

## Qué se construye
- Una firma de ClamAV con huella y versión correspondientes permite retener una copia privada.
- Una alerta `Heuristics.*`, fallo, ausencia del motor o señal estática mantiene `retain_review`, sin retención automática por esas señales.
- `no_match_no_clearance` significa ausencia de coincidencias y señales en esa consulta, nunca autorización general.
- Restaurar crea una copia 0600 en un directorio privado, verifica su huella, no reemplaza destinos existentes y conserva la retenida. No la ejecuta ni abre.
- SQLite registra ID, huella, tamaño, firma y estado. Hasta 100 registros; no se borran automáticamente. Cada muestra admite 1 MiB, por tanto las copias retenidas y restauradas pueden sumar hasta 200 MiB más registros.

Es una integración por solicitud sobre bytes, no un antivirus residente ni bloqueo de la utilización del original. La eliminación inmediata queda fuera de este laboratorio por la regla de no realizar acciones destructivas. Las funciones anteriores de borrado no se invocan.

## Archivos nuevos
- `immune_local/av_retention.py`: motor de decisión, almacén privado y restauración de copias.
- `lab_av_retention.py`: usa únicamente EICAR y el documento benigno incluidos en el proyecto; motor real, sin opción de simulación en el CLI.
- `tests/test_master_av_retention.py`: pruebas con dobles del motor, límites, integridad y errores.
- `scripts/validar_paso16.sh`: ejecuta solamente estas pruebas nuevas.

El adaptador `clamav.py`, filtros, SLM, sandbox y demás módulos anteriores no se modificaron. La tabla nueva `retention16` no sustituye las tablas antiguas. Cada ejecución de laboratorio crea su propio estado y conserva sus muestras.

## Preparar en Ubuntu VM
1. Descarga el ZIP desde esta conversación dentro de la VM.
2. En Archivos, abre Descargas. Clic derecho al ZIP → Extraer aquí.
3. Mueve la carpeta `immune_maestro_paso16` a `/home/charls/proyectos`. Dentro de esa carpeta debes ver `lab_av_retention.py`, `immune_local` y `tests`, no otra carpeta anidada con el mismo nombre.
4. Abre Terminal y ejecuta como usuario normal, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso16
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso16.sh
```

Esperamos `Ran 33 tests` y `OK`. Esas pruebas usan dobles: no demuestran que ClamAV real detecte EICAR en esta ejecución.

## Prueba real en la VM

```bash
python lab_av_retention.py
```

No requiere `AISLAR`: analiza bytes, no ejecuta código de las muestras. Usa `/usr/bin/clamscan`, que ya validaste en tu VM. El adaptador exige bases oficiales de hasta siete días; no descarga modelos ni envía muestras a la nube.

Esperamos:
- Estado general `passed_fixed_fixtures`.
- `measurement: real_clamav`.
- Control: `no_match_no_clearance`, sin retención.
- EICAR: `signature_snapshot_retained`, firma que identifica EICAR, restauración `restored_copy`.
- Ambos casos con `passed: true` y `original_intact: true`.
- `samples_executed: false`, `deletion_exercised: false`, reglas y confianza sin cambios.

Al final aparecen las rutas exactas del informe HTML y JSON. Para ver el HTML, abre Archivos → proyectos → immune_maestro_paso16 → reports → carpeta `av-retention-master16-...` más reciente → `report.html`. No requiere servidor ni localhost.

La carpeta de esa corrida contiene los originales ficticios y `state/retained16` y `state/restored16`. Los nombres de las copias son IDs. No los ejecutes: EICAR es un marcador de prueba y puede activar otros antivirus.

## Pruebas realizadas al entregar
En el entorno de desarrollo: 33 pruebas automatizadas aprobadas. La ejecución del adaptador real quedó bloqueada porque no está instalado ClamAV aquí; la prueba real en tu VM está pendiente. No se presenta un doble como motor real. Los archivos Python anteriores se comparan con el Paso 15 y se conservan sin cambios.

## Fallos y correcciones
- `blocked` o motor `unavailable`: no significa archivo limpio. Comprueba `clamscan --version`. Si falta, usa la instalación de dependencias del Paso 5; no ejecutes IMMUNE con sudo.
- Bases antiguas o error del motor: actualiza las bases con el procedimiento de FreshClam ya usado en la VM. Conserva el diagnóstico; no desactives el requisito para forzar un aprobado.
- Huella modificada, enlace, permisos inseguros o destino existente: restauración rechazada; se conserva el archivo existente. No cambies las comprobaciones para aceptar esa copia.
- Registro `prepared`: hubo interrupción o fallo de escritura. Queda identificado en inventario, no se declara retenido ni restaurable. El laboratorio no realiza recuperación automática de ese estado.
- Una restauración puede crear la copia y fallar después al registrar SQLite. El siguiente intento no la reemplaza: informa el fallo y conserva ambas copias. Los registros locales no son una garantía frente a otro proceso del mismo usuario o root.

No certifica protección general, ausencia de amenazas ni zero-days. No instala un servicio, monitorea descargas automáticamente ni contiene al original.
