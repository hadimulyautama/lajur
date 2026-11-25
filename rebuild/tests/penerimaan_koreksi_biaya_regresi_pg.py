"""The shared request guard must preserve ordinary partial expense correction."""
import json,os
from pathlib import Path
from uuid import UUID,uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import ap,DAY,lines,all_rows,rejected,CALL
from app import dokumen_biaya_laporan as reports


def run():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15444'
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
        doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'QA19 regresi Biaya',%s)",(doc,uuid4(),DAY,Jsonb([ap(111000),ap(111000)])))
        journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4())).fetchone()[0]
        payment=a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1131',3000000)",(doc,uuid4(),DAY)).fetchone()[0]
        original=[lines(a,journal),lines(a,payment)];before=all_rows(admin)
        rejected(lambda:a.execute(CALL,(doc,1,uuid4(),'QA19 regresi Biaya',Jsonb([ap(20000),ap(111000)]),'')))
        assert all_rows(admin)==before
        result=a.execute(CALL,(doc,1,uuid4(),'QA19 regresi Biaya',Jsonb([ap(50000),ap(111000)]),'Koreksi sintetis sah')).fetchone()[0]
        assert [lines(a,journal),lines(a,payment)]==original
        root=UUID(result['akar']);assert root==doc
        allocations=a.execute('SELECT jangkar_dokumen_id,jangkar_urutan,jurnal_id FROM lajur.konteks_pembayaran_biaya WHERE pembayaran_id=%s',(payment,)).fetchall()
        assert allocations==[(doc,1,payment)],allocations
        _,control=reports.pengakuan(a,DAY);assert all(x[-1]==0 for x in control),control
        receipt=dict(result='PASS',environment='synthetic-only localhost15444/schema19',checks=['expenseSavePostPay','A111000B111000paid30000A20kRejected','allBusinessRowsUnchangedOnReject','A50kCorrectionAccepted','originalExpenseAndPaymentGLImmutable','paymentAnchoredToOriginalItemA','AP_GL_controlZero'])
        (Path(os.environ['LAJUR_RECEIPT_TEST_BASE'])/'owner-expense-regression.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))


if __name__=='__main__':run()
