# Paso 25 · LRU de caché de resultados

## Objetivo
Eliminar metadatos caducados y luego los menos recientemente utilizados al insertar, respetando la capacidad. Conservar firmas, confianza, auditoría, hipótesis y archivos originales.

## Volver IMMUNE_Lab a 4 GB
1. En Ubuntu guarda tu trabajo, detén tus paneles con Ctrl+C y selecciona Apagar en el menú del sistema. Espera a que termine.
2. Vuelve al escritorio de Windows. Inicio → Windows PowerShell → clic derecho → Ejecutar como administrador. El indicador debe comenzar con PS C:\..., no charls@...$.
3. Ejecuta en PowerShell, una línea por vez:

```powershell
Get-VM -Name "IMMUNE_Lab" | Select-Object Name, State
```

El estado debe ser Off. Si sigue Running, espera el apagado de Ubuntu. No utilices un corte forzado.

```powershell
Set-VMMemory -VMName "IMMUNE_Lab" -DynamicMemoryEnabled $false -StartupBytes 4GB
Start-VM -Name "IMMUNE_Lab"
```

4. En Administrador de Hyper-V selecciona IMMUNE_Lab → Conectar. Inicia sesión en Ubuntu.
5. Abre Terminal en Ubuntu (Ctrl+Alt+T) y ejecuta:

```bash
free -h
```

Ubuntu debe mostrar aproximadamente 3.8 GiB disponibles como memoria total (una parte queda reservada). Este comando no espera 4 GiB libres: total y libre son distintos. No cambies Kali_Linux. La RAM dinámica permanece desactivada para las pruebas.

## Qué se construye e integración
- `immune_local/result_cache.py`: único módulo previo modificado. Reemplaza la expulsión FIFO por LRU con recencia diferida. Añade una columna access_seq e índice en la tabla de metadatos existente; las filas antiguas mantienen los datos, con secuencia inicial cero y desempate por fecha/clave.
- Los aciertos válidos registran recencia en RAM, sin escribir en cada lectura. Hasta 1000 claves pendientes; accesos repetidos ocupan una sola entrada. Al insertar o cerrar normalmente se guardan las secuencias pendientes en una transacción.
- Al insertar se limpian caducadas/futuras por reloj, y después entradas menos recientes hasta recuperar la capacidad. Por defecto se conservan hasta 1000 entradas con payload de hasta 4096 bytes. LRU solo decide qué recomputar, nunca qué archivo ejecutar o sitio aprobar.
- La caché mantiene su conexión de espera de 2 ms; el timeout del núcleo sigue en 5 segundos. Una escritura ocupada devuelve False y conserva recencia pendiente para un intento posterior. close() devuelve False si no pudo confirmar recencia; eso es pérdida de recencia, no aprobación ni corrupción declarada.
- `lab_lru.py`: demostración reproducible con capacidad dos y reloj ficticio; no usa el estado anterior del usuario.
- `tests/test_master_lru.py`: 17 pruebas nuevas de expulsión, TTL, persistencia, migración, locks y ausencia de cambios en confianza/hipótesis.
- `scripts/validar_paso25.sh`: pruebas nuevas y regresiones pertinentes.

review_cached ya usa ResultCache: el cambio queda integrado sin sustituir la API de revisión. El cambio de result_cache.py cambia su huella de política: resultados con la política antigua no se reutilizan como si pertenecieran a la nueva. Los filtros rápidos siguen ejecutándose en cada revisión. La caché de hipótesis y las aprobaciones persistentes son distintas y no se limpian mediante esta LRU.

## Archivos y cómo ejecutar en Ubuntu
Descarga el ZIP en el navegador de la VM y extrae la carpeta completa en Carpeta personal → proyectos. En la terminal Ubuntu:

```bash
cd ~/proyectos/immune_maestro_paso25
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso25.sh
```

No ejecutes estas líneas en PowerShell; no uses sudo. Las bases del laboratorio son nuevas, dentro de reports/lru-master25-.../state. No copies ni borres estados de pasos anteriores.

Esperado: 17 nuevas OK, 40 regresiones de capas OK (observación real opcional puede quedar skipped), 38 confianza OK. Estas regresiones se repiten porque se modificó la caché, no por cambio de RAM. El informe debe decir passed_own_fixtures, todos los checks true y final_close_recency_saved true.

## Qué demuestra el laboratorio
Inserta A y B, lee A y luego inserta C: B debe salir y A permanecer. Cierra y reabre para comprobar que la recencia confirmada persiste. Inserta D con TTL corto, avanza el reloj ficticio e inserta E: D caducado debe desaparecer antes de aplicar LRU. Hace 100 lecturas sin añadir cambios SQLite. Conserva la aprobación ficticia de confianza.

La limpieza se dispara en put(), no hay daemon/timer de limpieza en reposo. No borra muestras ni archivos originales: elimina filas derivadas recomputables de caché. No se usa malware ni se ejecutan las muestras.

## Verlo en el navegador
Abre report.html en la ruta que imprime la terminal mediante el gestor de archivos, o utiliza el panel:

```bash
python ui_immune.py serve --reports reports
```

En Firefox de Ubuntu abre http://127.0.0.1:8766, pega la clave de la terminal y pulsa Consultar. Si hay otro panel abierto, detén el anterior con Ctrl+C. Para todos los checks consulta report.html/report.json: el panel solo muestra campos resumidos.

## Pruebas reales realizadas al entregar
17 nuevas aprobadas. 40 de capas: 39 aprobadas, 1 observación real opcional omitida. 38 de confianza aprobadas. Total: 94 ejecutadas aprobadas y 1 omitida, sin fallos. Laboratorio SQLite real con datos y reloj ficticios: todos los checks true, recencia persistida y capacidad respetada. No se probó pérdida eléctrica ni carga de 48 horas; no se ejecutó el SLM.

## Análisis de fallos y correcciones
- put devuelve False por bloqueo: no se activa confianza ni se declara éxito. Se conserva la recencia pendiente; se puede reintentar después.
- close devuelve False: el cierre informa que no pudo persistir recencia. La siguiente apertura puede tener un orden anterior; no afecta la obligación de repetir filtros.
- cache corrupta o resultado inválido: get devuelve miss y se recalcula; no se interpreta como seguro.
- checks_failed/failed: comparte el JSON y el error. No marcar aprobado por completar el HTML.
- La migración puede fallar si otra conexión bloquea el esquema; no usa una base anterior durante la prueba, y comparte el error en vez de borrar la base.

No se encontraron fallos en los controles finales ejecutados. Se conservan estas limitaciones explícitas:

LRU exacta para accesos válidos de una instancia con cierres/inserciones normales; no ofrece orden global exacto entre procesos simultáneos. Una terminación forzada puede perder accesos recientes en RAM. La caducidad depende del reloj del sistema. El límite es de filas/payload, no un máximo de archivo físico: SQLite puede conservar páginas libres y WAL puede crecer por lectores prolongados. No se ejecuta VACUUM automático. No garantiza temperatura, rendimiento en disco lento ni prevención absoluta de saturación del almacenamiento. Los informes de pasos anteriores sobre FIFO describen esa versión histórica, no este nuevo comportamiento.
