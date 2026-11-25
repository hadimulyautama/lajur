"""A valid partial correction may exactly settle an item; editing an already fully-paid source stays blocked."""
from datetime import timedelta
from importlib import reload
from unittest.mock import patch
from uuid import UUID,uuid4
import os
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from koreksi_dokumen_pg import ap,all_rows,rejected,DAY,CALL
from parsial_koreksi_pg import FLAGS,PAY,REV
from app import main,dokumen_biaya_koreksi as domain,dokumen_biaya_laporan as reports


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    with settings(),patch.dict(os.environ,FLAGS),real(**base,autocommit=True) as admin,limited('a') as a:
        doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'PARTIAL-TO-SETTLED',%s)",(doc,uuid4(),DAY,Jsonb([ap(111000)])))
        a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4()))
        payment=a.execute(PAY,(doc,1,uuid4(),DAY+timedelta(days=1),3000000)).fetchone()[0]
        event=a.execute(CALL,(doc,1,uuid4(),'PARTIAL-TO-SETTLED',Jsonb([ap(30000)]),'Koreksi tepat nilai dibayar')).fetchone()[0];target=UUID(event['pengganti'])
        assert a.execute('SELECT jumlah,dibayar,minimum_bruto,jangkar_dokumen_id FROM lajur.item_biaya_terbaca WHERE dokumen_id=%s',(target,)).fetchone()==(3000000,3000000,3000000,doc)
        assert not domain.info(a,target)['boleh_ubah'] and 'lunas' in domain.info(a,target)['alasan_blokir']
        assert all(x[-1]==0 for x in reports.pengakuan(a,DAY+timedelta(days=1))[1])
        before=all_rows(admin);rejected(lambda:a.execute(PAY,(target,1,uuid4(),DAY+timedelta(days=1),1)));assert all_rows(admin)==before
        client=TestClient(reload(main).app,base_url=origin);expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        path='/biaya/dokumen/'+str(target);html=expect(client.get(path),200).text
        assert 'Lunas' in html and 'Rp0,00' in html and 'Koreksi pembayaran item 1' in html
        assert 'Item sudah lunas' in expect(client.get(path+'/item/1/bayar'),200).text
        assert 'Ubah dokumen yang seluruh utangnya lunas belum didukung' in expect(client.get(path+'/ubah'),200).text
        a.execute(REV,(target,payment,uuid4(),DAY+timedelta(days=2),'Buka kembali lunas sintetis'))
        assert domain.info(a,target)['boleh_ubah'] and a.execute('SELECT jumlah-dibayar FROM lajur.item_biaya_terbaca WHERE dokumen_id=%s',(target,)).fetchone()==(3000000,)
        print('PASS partial111 paid30 -> corrected30 becomes Lunas/AP0 with original anchor; no extra pay/Edit; original payment reversal reopens AP30 and allowed partial correction',flush=True)

if __name__=='__main__':checks()
