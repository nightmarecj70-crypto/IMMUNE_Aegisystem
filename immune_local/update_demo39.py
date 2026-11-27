"""Demostración de firmas reales con textos benignos; sin servicios ni muestras."""
from pathlib import Path
import tempfile
from .update_crypto39 import generate_key,read_file,write_new,UpdateError
from .signed_package39 import make_package,verify_package
from .update_store39 import init_store,install,rollback,status,rotation_packet,apply_rotation,load_trust

def run_demo(folder):
    checks={};store=folder/'lab-store'
    # Claves efímeras fuera de proyecto y reportes; eliminadas al salir de la demo.
    with tempfile.TemporaryDirectory(prefix='immune39-demo-keys-') as temporary:
        keys=Path(temporary);first,pub1,id1=generate_key(keys/'one');second,pub2,id2=generate_key(keys/'two')
        init_store(store,read_file(pub1,128));before=read_file(store/'lab_data.sqlite3',1024**2)
        bundle1=make_package({'control.txt':b'IMMUNE39 benign version1\n'},1,first)
        bundle2=make_package({'control.txt':b'IMMUNE39 benign version2\n'},2,first)
        one=folder/'version1.zip';two=folder/'version2.zip';write_new(one,bundle1);write_new(two,bundle2)
        checks['signature_verified']=verify_package(bundle1,load_trust(store))[0]['sequence']==1
        checks['version1_activated']=install(store,one)['sequence']==1
        checks['version2_activated']=install(store,two)['sequence']==2
        checks['previous_restored']=rollback(store)['restored_sequence']==1
        checks['antirollback_floor_preserved']=status(store)['state']['highest_sequence']==2
        try:install(store,one)
        except UpdateError:checks['old_package_rejected']=True
        else:checks['old_package_rejected']=False
        packet=rotation_packet(store,first,read_file(pub2,128),[id1])
        write_new(folder/'rotation.json',packet)
        checks['signed_rotation_applied']=apply_rotation(store,packet)['generation']==2
        bundle3=make_package({'control.txt':b'IMMUNE39 benign version3\n'},3,second)
        three=folder/'version3.zip';write_new(three,bundle3)
        checks['new_key_package_activated']=install(store,three)['sequence']==3
        try:verify_package(bundle2,load_trust(store))
        except UpdateError:checks['revoked_key_rejected']=True
        else:checks['revoked_key_rejected']=False
        try:verify_package(bundle3[:-4],load_trust(store))
        except UpdateError:checks['truncated_package_rejected']=True
        else:checks['truncated_package_rejected']=False
        checks['sqlite_bytes_preserved']=read_file(store/'lab_data.sqlite3',1024**2)==before
    checks['ephemeral_keys_removed']=not keys.exists()
    return {'stage':'master_step_39_signed_update_demo','status':'passed_fixed_laboratory_demo' if all(checks.values()) else 'failed',
        'checks':checks,'scope':'own_new_private_store_and_benign_text_versions_only',
        'signature_algorithm':'Ed25519_OpenSSL','installed_services_modified':False,'payload_executed':False,
        'production_update_validated':False,'power_loss_tested':False,'independent_publisher_authenticated':False,
        'real_immune_sqlite_migrations_validated':False,'license_review_completed':False,
        'thermal_validation_completed':False,'full_stack_48h_validated':False,'commercial_release_ready':False,
        'limitation':'Claves y almacén locales de laboratorio. Mismo UID/root puede alterar confianza y contadores. '
        'Puntero de estado reemplazado atómicamente, no ensayo físico de fallo eléctrico. SQLite propio y esquema declarado, '
        'sin migración de la base real. No instala servicios ni ejecuta los archivos del paquete.'}
