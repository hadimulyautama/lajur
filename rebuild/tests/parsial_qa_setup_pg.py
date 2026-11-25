"""Owner prepares fresh synthetic sources once; QA gets an explicit operation budget afterward."""
import json,os,pathlib
from unittest.mock import patch
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real
from test_dokumen_biaya import item
from koreksi_dokumen_pg import ap,DAY
from parsial_koreksi_pg import FLAGS,PAY
from app import dokumen_biaya_parsial_gate as gate


def checks():
    state=json.loads(pathlib.Path('/private/tmp/lajur-parsial-0016-current.json').read_text());B=pathlib.Path(state['base']);path=B/'partial-qa-source.json'
    assert state['target_id']=='ee5dfc5696fa3ca8e54a643f44d489a1d5a624b4f18df3ebe3b572082e0c1ed9' and state['stage']=='0016-installed-lab-only' and os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    assert not path.exists(),'Read existing setup instead of reseeding'
    with settings(),patch.dict(os.environ,FLAGS),real(**base,autocommit=True) as admin,limited('a') as a:
        assert gate.ready(a)
        def create(rows):
            doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'QA-PARTIAL-NEW',%s)",(doc,uuid4(),DAY,Jsonb(rows)))
            a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4()));return doc
        primary=create([ap(111000),ap(111000)]);payment=a.execute(PAY,(primary,1,uuid4(),DAY,3000000)).fetchone()[0]
        full=create([ap(10)]);a.execute(PAY,(full,1,uuid4(),DAY,1000))
        person=a.execute('SELECT id FROM lajur.kontak WHERE char_length(nama)=160 LIMIT 1').fetchone()[0]
        bank=a.execute("SELECT kode FROM lajur.rekening WHERE char_length(kode)=40 AND aktif AND kategori='aset' LIMIT 1").fetchone()[0]
        cash=item(person,jumlah='111000',akun_kas=bank);owed=dict(ap(111000),penerima=str(person))
        long=create([cash,owed]);a.execute(PAY,(long,2,uuid4(),DAY,3000000))
        result=dict(target_id=state['target_id'],port=15439,primary=str(primary),original_payment=str(payment),full_paid_readonly=str(full),long_mixed_paid_readonly=str(long),day=DAY.isoformat(),primary_before=dict(A=11100000,B=11100000,paid_A=3000000,remaining=19200000),budget='Exactly2 native Edit Saves primary->leaf:390 A50/B111,1366 same amounts but changed description; then1 new payment10A and1 reverse original30 on currentleaf. No other payment/master/setup. Long/full sources read-only.')
        path.write_text(json.dumps(result,indent=2));path.chmod(0o600)
        print('PASS fresh QA sources prepared: primaryA111/B111 paid30A; full-paid10; readonly long160/bank40 mixed with APpaid30. No old payment changed.',flush=True)

if __name__=='__main__':checks()
