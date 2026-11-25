"""Apply0017 twice only inside the externally identity-guarded synthetic15440 lab."""
import hashlib,json,os,pathlib,subprocess,sys
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import all_rows
from app import dokumen_biaya_langsung_gate as direct,dokumen_biaya_koreksi_gate as gate


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15440'
    pointer=pathlib.Path('/private/tmp/lajur-direct-0017-current.json');state=json.loads(pointer.read_text());cid=state['target_id'];folder=pathlib.Path(state['base'])
    assert cid=='bdf7b72df96782bab764d8bb57a9bf7768789ec621714f981be763df8d6ccf14' and state['stage']=='0016-restored-synthetic'
    root=pathlib.Path(__file__).resolve().parents[1];payload=(root/'migrations/0017_koreksi_biaya_langsung.sql').read_bytes()
    rendered=subprocess.check_output([sys.executable,'-B',str(root/'tools/migrasi_koreksi_langsung.py'),'--sql'])
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        assert not direct.installed(a);before=all_rows(admin)
        sequences=admin.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename").fetchall()
        for turn in (1,2):
            r=subprocess.run(['docker','exec','-i',cid,'psql','-X','-qAtw','-v','ON_ERROR_STOP=1','-U','postgres','-d','postgres'],input=rendered,capture_output=True)
            (folder/f'apply0017-{turn}.log').write_bytes(r.stdout+r.stderr)
            assert r.returncode==0 and b'LAJUR_MIGRATION_0017_KOREKSI_LANGSUNG_OK' in r.stdout
            assert direct.installed(a) and direct.ready(a) and direct.ready(b) and gate.ready(a)
        after=all_rows(admin);assert all(v==after[k] for k,v in before.items() if k!='migrasi_modul')
        assert admin.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename").fetchall()==sequences
        assert admin.execute('SELECT sha256 FROM lajur.migrasi_modul WHERE versi=%s',(direct.VERSION,)).fetchone()==(hashlib.sha256(payload).hexdigest(),)
        assert a.execute("SELECT has_table_privilege(current_user,'lajur.migrasi_modul','SELECT')").fetchone()==(False,)
    state.update(stage='0017-installed-synthetic',sql0017_sha256=hashlib.sha256(payload).hexdigest(),rendered0017_sha256=hashlib.sha256(rendered).hexdigest());pointer.write_text(json.dumps(state,indent=2))
    print('PASS0017 two-pass migration/idempotence, immutable46table data except marker, sequence last_values, staff metadata readiness without registry grant',flush=True)

if __name__=='__main__':checks()
