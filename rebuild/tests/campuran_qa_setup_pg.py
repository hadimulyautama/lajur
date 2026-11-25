"""Prepare only additional disposable long-token source for independent mixed UI review."""
import json,os,pathlib
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from koreksi_dokumen_pg import DAY,ap
from test_dokumen_biaya import item
from app import dokumen_biaya_koreksi as domain

B=pathlib.Path(os.environ['LAJUR_EDIT_LAB_BASE'])
with settings(),limited('a') as a:
    primary=json.loads((B/'mixed-qa-source.json').read_text());assert domain.info(a,primary['id'])['boleh_ubah']
    code='QALONG-'+uuid4().hex+'X'
    assert len(code)==40
    a.execute("SELECT lajur.buat_rekening(%s,'Rekening kas panjang sintetis','aset','debit','1100')",(code,))
    supplier=uuid4();name='QALONG'+('N'*154);assert len(name)==160
    a.execute("SELECT lajur.simpan_kontak(%s,0,ARRAY['pemasok'],%s,'','','','',%s,'',true)",(supplier,name,Jsonb({})))
    source=uuid4();rows=[item(supplier,jumlah='111000',akun_kas=code),ap(111000)]
    rev=a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'MIX-LONG-READONLY-QA',%s)",(source,uuid4(),DAY,Jsonb(rows))).fetchone()[0]
    journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(source,rev,uuid4())).fetchone()[0]
    meta=domain.info(a,source);assert meta['boleh_ubah']
    primary['long_readonly_source']=dict(id=str(source),number=meta['nomor_akar'],cash_account=code,recipient_length=len(name),journal=str(journal),scope='Read-only browser; no edit/payment on this long-token source')
    primary['authorized_UI_corrections']=dict(count=2,source=primary['id'],first='cash111k + AP20k + newAP10k =141k',second='cash111k + AP21k + AP10k =142k',scope='Two explicit normal UI corrections only on primary then its leaf; all old payments unchanged')
    (B/'mixed-qa-source.json').write_text(json.dumps(primary,indent=2));print('PASS untouched primary and new long160recipient/40cash-account source ready for independent mixed QA',flush=True)
