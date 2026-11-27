# Alcance y fronteras del actualizador39

Entrada no confiable: bytes de un ZIP importado localmente y metadatos de rotación. La clave pública debe proceder de confianza aprovisionada por el operador, fuera de los metadatos del propio paquete. Se verifican formato y límites antes de descomprimir contenido, firma antes de preparar archivos y hash por cada miembro. No hay descargas, ejecución de payload ni callbacks del paquete.

La operación de confianza pertenece al mismo usuario que el almacén de laboratorio. No existe protección contra ese UID o root. Cambiar trust.json, state.json, código o motor OpenSSL puede invalidar las garantías; esta entrega no simula resistencia ante esa autoridad. Un firmante autorizado también puede firmar código defectuoso: firma e integridad no son análisis de malware.

La compatibilidad de datos ensayada corresponde al SQLite benigno del almacén, no al esquema real del núcleo0.8.0. No hay downgrade de datos ni migración implícita. La vuelta explícita a una copia anterior conserva la secuencia máxima, mientras la siguiente importación exige superarla. Los escenarios físicos de alimentación/disco y compromiso del firmante quedan pendientes.

Artefactos de demostración: clave privada efímera fuera del proyecto, borrada al finalizar; clave pública y huella conservadas con el artefacto fuente. Esta huella identifica una clave de laboratorio, no una empresa. La firma del ZIP interno cubre fuentes/metadatos; el ZIP exterior es el medio de entrega y su manifiesto de hashes local no autentica autoría.

Cierre del39: infraestructura y controles benignos implementados; actualizador de producción y redistribución siguen pendientes de revisión. No poner commercial_release_ready=true al concluir estas pruebas.
