"""Explicit synthetic setup for the independently owned browser test phase."""
import json,os,pathlib
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import DAY,ap
from app import dokumen_biaya_koreksi as domain,dokumen_biaya_draf_web as web

with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15438'
    root=uuid4()
    revision=a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'QA-UNPAID-EDIT-ENTRY',%s)",(root,uuid4(),DAY,Jsonb([ap(111000),ap(111000)]))).fetchone()[0]
    journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(root,revision,uuid4())).fetchone()[0]
    eligible=domain.info(a,root);assert eligible['boleh_ubah']
    fixtures={'eligible':dict(eligible),'blocked':{}}
    for ident, in a.execute('SELECT id FROM lajur.posting_dokumen_biaya ORDER BY id').fetchall():
        meta=domain.info(a,ident)
        if meta['boleh_ubah']:continue
        items=web._detail_items(a,ident)
        kinds={x[7] for x in items};owed=sum(x[6] for x in items if x[7]=='terutang');remaining=sum(x[8] for x in items if x[7]=='terutang')
        kind='stale' if meta['pengganti'] else ('mixed' if len(kinds)>1 else 'cash' if kinds=={'langsung'} else 'paid' if remaining==0 and owed else 'partial')
        if kinds=={'terutang'} and a.execute('SELECT 1 FROM lajur.pembayaran_item_biaya p JOIN lajur.koreksi_pembayaran_item k ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id) WHERE p.dokumen_id=%s LIMIT 1',(ident,)).fetchone():kind='ever-reversed'
        fixtures['blocked'].setdefault(kind,dict(meta))
    paid=uuid4()
    paid_revision=a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'QA-PAID-EDIT-BLOCKED',%s)",(paid,uuid4(),DAY,Jsonb([ap(10000)]))).fetchone()[0]
    a.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(paid,paid_revision,uuid4()))
    a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1110',1000000)",(paid,uuid4(),DAY))
    fixtures['blocked']['paid']=dict(domain.info(a,paid))
    fixtures.update(environment='synthetic-only PG18.7 localhost15438',allowed_financial_actions='Two explicit normal UI corrections on eligible root and then leaf (390/1366); replay with same key; no payments on previous fixture documents. Other browser actions read-only. No period/archive mutations until separately scheduled.',original_journal=str(journal),initial_rows=2,initial_total_minor=22200000)
    target=pathlib.Path(os.environ['LAJUR_EDIT_LAB_BASE'])/'qa-fixtures.json';target.write_text(json.dumps(fixtures,indent=2,default=str));target.chmod(0o600)
    print('PASS synthetic untouched allAP222k source prepared for exclusive QA; blocked classes:',','.join(sorted(fixtures['blocked'])),flush=True)
