"""Mixed cash plus partially paid AP keeps recognition cash fixed and payment anchors intact."""
from datetime import timedelta
from unittest.mock import patch
from uuid import UUID,uuid4
import os
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real
from test_dokumen_biaya import item
from koreksi_dokumen_pg import ap,all_rows,rejected,DAY,CALL,lines
from parsial_koreksi_pg import FLAGS,PAY
from app import dokumen_biaya_koreksi as domain,dokumen_biaya_preview as preview,dokumen_biaya_koreksi_web as edit_web,dokumen_biaya_laporan as reports


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    with settings(),patch.dict(os.environ,FLAGS),real(**base,autocommit=True) as admin,limited('a') as a:
        cash=item(fid('pemasok-a'),jumlah='111000');source=uuid4();rows=[cash,ap(111000),ap(111000)]
        a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'PARTIAL-MIXED',%s)",(source,uuid4(),DAY,Jsonb(rows)))
        old=a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(source,uuid4())).fetchone()[0]
        payment=a.execute(PAY,(source,2,uuid4(),DAY+timedelta(days=1),3000000)).fetchone()[0]
        meta=domain.info(a,source);assert meta['boleh_ubah'] and 1 in meta['item_kas'] and 2 in meta['item_bayar']
        changed=[cash,ap(50000),ap(111000)];values=dict(nomor=meta['nomor_akar'],tanggal=DAY.isoformat(),referensi='PARTIAL-MIXED',items=changed)
        computed,labels=preview.hitung(a,values);edit_web._locked(values,meta,1);edit_web._cash_preview(computed,meta)
        html=edit_web._comparison(a,source,computed,labels,check_cash=True)
        assert all(s in html for s in ('Rp272.000,00','Rp111.000,00','Rp161.000,00','Rp131.000,00'))
        event=a.execute(CALL,(source,1,uuid4(),'PARTIAL-MIXED',Jsonb(changed),'Koreksi campuran sebagian')).fetchone()[0];target=UUID(event['pengganti'])
        assert sorted(lines(a,event['jurnal']))==sorted([('5600',27200000,0),('1110',0,11100000),('2100',0,16100000)])
        assert admin.execute('SELECT dokumen_id,urutan,jumlah FROM lajur.pembayaran_item_biaya WHERE jurnal_id=%s',(payment,)).fetchone()==(source,2,3000000)
        assert sum(x[-1] for x in reports.pengakuan(a,DAY+timedelta(days=1))[0] if x[2]==target)==13100000
        for replacement in ([dict(cash,jumlah='110000'),ap(50000),ap(111000)],[cash,ap(20000),ap(111000)],[cash,ap(50000)]):
            before=all_rows(admin);rejected(lambda:a.execute(CALL,(target,1,uuid4(),'PARTIAL-MIXED',Jsonb(replacement),'Usulan tidak sah sintetis')));assert all_rows(admin)==before
        assert all(x[-1]==0 for x in reports.pengakuan(a,DAY+timedelta(days=1))[1])
        print('PASS mixed partial: recognitioncash111 fixed, paid30 stays original APitem2, replacement272/AP161/remain131, preview/GLcontrol0; changedcash/belowfloor/removedsourceitem rejected atomically',flush=True)

if __name__=='__main__':checks()
