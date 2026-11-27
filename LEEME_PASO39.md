# IMMUNE · Paso39 · Paquetes y actualización local firmados

## Objetivo
Firmar paquetes fuente y sus metadatos, verificar antes de preparar una copia nueva y permitir restauración compatible en un almacén separado. La demo no actualiza el servicio instalado, no ejecuta archivos del paquete y no inicia48horas.

## Qué se construye
- `update_crypto39.py`: claves Ed25519 y firma/verificación con `/usr/bin/openssl`3. Operaciones acotadas, sin shell ni red. Claves privadas fuera del proyecto, archivos0600 y directorios0700. No se imprimen secretos. OpenSSL faltante o timeout bloquean la operación.
- `signed_package39.py`: manifiesto JSON canónico firmado que incluye canal laboratorio, secuencia, esquema, clave y huellas/tamaños de todos los archivos. ZIP acotado, sin enlaces, cifrado, rutas de escape, duplicados, archivos adicionales ni directorios centrales excesivos. Verifica una copia en memoria y no vuelve a abrir el paquete para extraerlo.
- `update_store39.py`: lock exclusivo, staging propio, verificación de la copia extraída y reemplazo atómico de `state.json`. Ese archivo apunta a la copia actual y anterior y guarda la secuencia máxima. No hay activación del código en procesos reales.
- `update_demo39.py`: textos fijos benignos, firmas reales, dos claves efímeras externas, tres versiones, restauración y rotación/revocación firmada.
- `lab_update39.py`: CLI de laboratorio. El comando install significa preparar/seleccionar una copia dentro de su almacén privado; no instalar en/opt ni sustituir archivos del sistema.

Firmar verifica que los bytes corresponden a una clave pública que se decidió confiar. No demuestra que el contenido sea benigno ni autentica independientemente la empresa/autores. Una clave incluida junto al paquete necesita un canal independiente para acreditar identidad comercial; aquí se identifica expresamente como laboratorio.

## Archivos
Proyecto completo basado en38. El núcleo anterior permanece sin cambios. `dist39/` incluye una copia fuente firmada de laboratorio y su clave pública, nunca la privada. `license_inventory39.json` registra dependencias y pendientes; no equivale a revisión legal terminada. Los informes viejos se conservan en tus carpetas originales, no se reescriben.

## Cómo ejecutar/probar en Ubuntu
Descomprime en `~/proyectos/immune_maestro_paso39`. Ejecuta como usuario normal, sin sudo. No requiere Selenium ni paquetes Python nuevos; necesita OpenSSL3 del sistema:

```bash
cd ~/proyectos/immune_maestro_paso39
openssl version
python3 -m unittest discover -s tests -p test_master_update39.py -v
python3 lab_update39.py demo
```

Esperado:43pruebas nuevas y `passed_fixed_laboratory_demo`, con todas las entradas de checks en true. Se crea solo una carpeta nueva bajo reports. Las claves privadas efímeras se crean fuera de esa carpeta y se eliminan al terminar; las claves públicas, firmas, textos y registros se pueden conservar. No se utilizan malware ni fallos destructivos reales.

Comparte las pruebas y el resultado de la demo. Si falta OpenSSL3 o hay un error, comparte el mensaje antes de instalar o modificar dependencias. No ejecutar las48horas ahora.

## Uso manual opcional: no necesario para la primera prueba
Mantén las claves fuera del repositorio/ZIP. Los nombres siguientes son de laboratorio y no acreditan identidad comercial. No reutilices su confianza para distribución comercial:

```bash
python3 lab_update39.py keygen --directory ~/.local/share/immune-lab39-keys/author1
python3 lab_update39.py build --key ~/.local/share/immune-lab39-keys/author1/private.pem --sequence 1 --output ~/.local/share/immune-lab39-packages/version1.zip
python3 lab_update39.py init --store ~/.local/share/immune-lab39-vault --public-key ~/.local/share/immune-lab39-keys/author1/public.der
python3 lab_update39.py verify --store ~/.local/share/immune-lab39-vault --package ~/.local/share/immune-lab39-packages/version1.zip
python3 lab_update39.py install --store ~/.local/share/immune-lab39-vault --package ~/.local/share/immune-lab39-packages/version1.zip
python3 lab_update39.py status --store ~/.local/share/immune-lab39-vault
```

El almacén debe ser nuevo/vacío al inicializarlo. El código fuente se copia como datos; ningún paquete se ejecuta. Se excluyen reportes, venv, archivos ocultos, dist39, claves de formatos conocidos, configuraciones.local y el manifiesto externo para evitar referencias recursivas. El manifiesto interno firmado cubre el contenido real. Esa selección no es un detector universal de secretos; revisar antes de distribuir.

## Antirollback y restauración
Una instalación nueva exige secuencia mayor que highest_sequence. Repetir el mismo paquete o importar uno viejo se rechaza. La restauración explícita a la copia anterior no reduce ese contador. Revisa también la firma actual de la copia anterior: una clave revocada ya no sirve para restaurar.

```bash
python3 lab_update39.py rollback --store ~/.local/share/immune-lab39-vault
```

Se compara el esquema declarado con `PRAGMA user_version` de la base SQLite de laboratorio creada por init. No se abre la base real de IMMUNE, no hay migraciones de producción y el número de esquema por sí solo no demuestra compatibilidad semántica. Un esquema distinto bloquea instalación y restauración. La demo verifica que los bytes de su SQLite permanecieron intactos.

## Rotación/revocación
La nueva clave se incorpora mediante un paquete de confianza firmado por una clave activa anterior. Incluye generación creciente y huella de la confianza previa; aplicar la misma rotación otra vez se rechaza. No se admite autoaprobar una clave desconocida. La revocación es explícita y no hay recuperación automática si se pierden todas las claves privadas.

La demo ejercita rotación y revocación. Para operación manual consulta `python3 lab_update39.py rotate --help` y `apply-rotation --help`. No sustituir trust.json a mano para saltarse una firma fallida.

## Límites de tamaño y persistencia
Paquete máximo16MiB, archivo individual2MiB, contenido32MiB, hasta1000archivos y8copias en el almacén;128MiB de versiones en total. No incluye modelos GGUF ni motores binarios. No se borra historial para hacer espacio. Los archivos preparados son0600 y no ejecutables; todos quedan debajo de un directorio privado.

El puntero se reemplaza atómicamente tras escribir/verificar y solicitar fsync. Una caída anterior al commit puede dejar una copia huérfana, conservando el puntero previo. Si falla el almacenamiento después del reemplazo, consulta status: no se promete que toda excepción signifique que nada cambió. No se han hecho pruebas físicas de corte eléctrico ni validado todos los sistemas de archivos.

## Pruebas ejecutadas y fallos
43pruebas nuevas y16regresiones de integridad aprobadas en desarrollo. Firma/verificación Ed25519 reales con OpenSSL3.0.13. Demo real sobre datos temporales propios aprobada. Fallos de staging/commit son inyecciones, sin cortar servicios ni alimentación. También se rechazan paquetes alterados, truncados, claves equivocadas/revocadas, rutas de escape, miembros ZIP extra/duplicados/enlaces, esquemas distintos y secuencias viejas.

El controlador completo como usuario normal queda para tu VM; aquí el cambio de grupos está restringido. No se repiten las pruebas térmicas, motores ni48horas.

## Análisis de fallos y correcciones
Cualquier estado blocked conserva la falta de validación; no usar una clave recibida en el propio paquete para evitarlo. Es obligatorio aprovisionar confianza explícitamente antes de verificar. Ausencia de OpenSSL y plazos excedidos se reportan como bloqueo. Se normalizan segmentos de ruta al impedir claves dentro del proyecto. No se sobrescriben claves, paquetes ni almacenes existentes por inicialización.

## Pendientes comerciales
La cuenta propietaria y root pueden modificar código, claves de confianza y contadores locales. No hay anclaje independiente del contador, identidad comercial, caducidad de metadatos, recuperación completa de claves ni revisión de redistribución terminada. La instalación de producción con privilegios separados, migraciones reales, auditoría externa, validación térmica, ARM/móviles y36D siguen pendientes. El Paso40 debe conservar esas puertas; firmar el paquete no las aprueba.

Fuentes: https://docs.openssl.org/3.0/man1/openssl-genpkey/ y https://docs.openssl.org/3.1/man1/openssl-pkeyutl/ .
