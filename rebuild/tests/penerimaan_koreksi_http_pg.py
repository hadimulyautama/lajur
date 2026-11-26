"""Normal signed-in HTTP entry points on isolated synthetic data, no hosted writes."""
import json
import os
from html.parser import HTMLParser
from importlib import reload
from pathlib import Path
from uuid import UUID,uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import faktur_jasa,penerimaan_koreksi_web as corr
from biaya_terutang_pg import limited,settings
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from penerimaan_koreksi_pg import counts,document,balance,lines,receive,B_DAY


class Fields(HTMLParser):
    def __init__(self,html):
        super().__init__();self.values={};self.feed(html)
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if tag=='input' and d.get('type')=='hidden' and d.get('name'):self.values[d['name']]=d.get('value','')


def run():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15444'
    out=Path(os.environ['LAJUR_RECEIPT_TEST_BASE']);owner=json.loads((out/'owner-oracle.json').read_text());service=UUID(owner['service'])
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
        import app.main as main
        app=reload(main).app;c=TestClient(app,base_url=origin)
        expect(c.get('/health'),200);expect(c.get('/penjualan'),401)
        expect(c.get('/login'),200);expect(submit(c,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=c.cookies['lajur_login_csrf'])),303)
        doc,j,pa,pb=document(a,service);path=corr.path(doc,pa);before=counts(admin);original=[lines(a,x) for x in(j,pa,pb)]
        html=expect(c.get('/penjualan/'+str(doc)),200).text;assert 'Riwayat penerimaan' in html and path in html and 'Koreksi' in html
        editor=expect(c.get(path),200).text;form=Fields(editor).values
        form.update(rekening='1130',jumlah='300000',catatan='Koreksi HTTP sintetis',aksi='periksa')
        response=expect(submit(c,path+'/pratinjau',form),200);preview=response.json();assert 'Rp600.000,00' in preview['html'] and preview['tinjauan']
        assert counts(admin)==before
        # No-JS fallback stays in the same editor and does not write.
        review=expect(submit(c,path,form),200).text;assert 'Dampak koreksi' in review and 'Rp600.000,00' in review
        assert counts(admin)==before
        expect(c.get('/penjualan/'+str(doc)+'#riwayat-penerimaan'),200);assert counts(admin)==before
        bad=dict(form,aksi='simpan',tinjauan='é');rejected=expect(submit(c,path,bad),422);assert 'data-review-retry="1"' in rejected.text;assert counts(admin)==before
        bad=dict(form,aksi='simpan',tinjauan=preview['tinjauan'],jumlah='200000');expect(submit(c,path,bad),422);assert counts(admin)==before
        for values,status in [(dict(form,csrf='invalid'),403),(dict(form,company=str(uuid4())),409)]:
            expect(submit(c,path+'/pratinjau',values),status);assert counts(admin)==before
        # Only the explicitly reviewed values may post; exact retry returns303.
        saving=dict(form,aksi='simpan',tinjauan=preview['tinjauan'])
        saved=expect(submit(c,path,saving),303);assert 'Koreksi penerimaan berhasil disimpan.' in expect(c.get(saved.headers['location']),200).text
        after=counts(admin);expect(submit(c,path,saving),303);assert counts(admin)==after
        assert balance(a,doc)==60000000 and [lines(a,x) for x in(j,pa,pb)]==original
        html=expect(c.get('/penjualan/'+str(doc)),200).text
        assert 'Sisa Rp600.000,00' in html and 'Jejak koreksi penerimaan' in html and path+'"' not in html
        with patch.dict(os.environ,{'LAJUR_KOREKSI_PENERIMAAN_ENABLED':'0'}):
            html=expect(c.get('/penjualan/'+str(doc)),200).text;assert 'Sisa Rp600.000,00' in html and 'Jejak koreksi penerimaan' in html and '>Koreksi</a>' not in html
            expect(c.get(path),404)
        # B/new receipt after preview makes save stale without any partial correction.
        doc,j,pa,pb=document(a,service);path=corr.path(doc,pa);form=Fields(expect(c.get(path),200).text).values
        form.update(rekening='1130',jumlah='300000',catatan='',aksi='periksa');preview=expect(submit(c,path+'/pratinjau',form),200).json()
        receive(a,doc,1000000,B_DAY,'1120');before=counts(admin)
        response=expect(submit(c,path,dict(form,aksi='simpan',tinjauan=preview['tinjauan'])),409)
        assert '300000' in response.text and counts(admin)==before and balance(a,doc)==49000000
        assert all(x[3]==0 for x in faktur_jasa.laporan(a,B_DAY)[2])
        receipt=dict(result='PASS',environment='synthetic-only localhost15444/schema19',checks=['health','signedOutProtection','historyEntry','readOnlyPreview','cancel','noJSreview','malformedToken422','tamperedReview422','csrf403','wrongCompany409','save303','retry303noDuplicate','immutableInvoiceAndOtherReceipt','flagOffReader','staleSave409RetainsInput'])
        (out/'owner-http.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))


if __name__=='__main__':run()
