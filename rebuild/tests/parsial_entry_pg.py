"""Normal HTTP entry: Save Expense, partial payment, Edit, payment/reversal on latest version."""
from datetime import timedelta
from importlib import reload
from unittest.mock import patch
from uuid import UUID,uuid4
import os
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from test_pajak_stream import Markup
from campuran_entry_pg import fields
from koreksi_dokumen_pg import ap,all_rows,DAY
from app import main,dokumen_biaya_koreksi as domain,dokumen_biaya_laporan as reports
from parsial_koreksi_pg import FLAGS


def inputs(html,names):return {k:Markup(html).find('input',name=k)[-1]['value'] for k in names}

def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    with settings(),patch.dict(os.environ,FLAGS),real(**base,autocommit=True) as admin,limited('a') as a:
        client=TestClient(reload(main).app,base_url=origin);expect(client.get('/health'),200)
        expect(client.get('/login'),200);expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        new=expect(client.get('/biaya/dokumen/baru',follow_redirects=False),303).headers['location'];rows=[ap(111000),ap(111000)]
        source_path=expect(submit(client,new.split('?')[0],fields(expect(client.get(new),200).text,rows,action='simpan_langsung')),303).headers['location'];source=UUID(source_path.rsplit('/',1)[-1]);number=domain.info(a,source)['nomor_akar']
        assert source_path in expect(client.get('/biaya',params={'q':number}),200).text
        paypath=source_path+'/item/1/bayar';h=expect(client.get(paypath),200).text
        p=inputs(h,('csrf','company','request_key'));p.update(tanggal=(DAY+timedelta(days=1)).isoformat(),rekening='1110',jumlah='30000')
        expect(submit(client,paypath,p),303);payment=admin.execute('SELECT jurnal_id FROM lajur.pembayaran_item_biaya WHERE dokumen_id=%s',(source,)).fetchone()[0]
        html=expect(client.get(source_path),200).text;assert 'Dibayar sebagian' in html and 'Rp81.000,00' in html
        h=expect(client.get(source_path+'/ubah'),200).text
        assert 'Bruto minimum untuk seluruh histori: Rp30.000,00' in h
        assert Markup(h).find('input',name='item[1][penerima]')[-1]['type']=='hidden'
        low=fields(h,[ap(20000),ap(111000)],action='simpan_koreksi');low['alasan']='Koreksi biaya sebagian HTTP'
        before=all_rows(admin)
        preview=expect(submit(client,source_path+'/ubah/pratinjau',dict(low,aksi='periksa')),422).json()
        assert 'Item 1' in preview['message'] and 'Rp30.000,00' in preview['message'] and not preview['can_save']
        rejected=expect(submit(client,source_path+'/ubah',low),422)
        assert '20000' in rejected.text and 'puncak pembayaran historis' in rejected.text
        expect(client.get(source_path),200);assert all_rows(admin)==before
        print('PASS normal direct Save→partial pay30→history Edit; A20 preview/native rejected, retained input and Cancel/read no business writes',flush=True)
        valid=fields(h,[ap(50000),ap(111000)],action='simpan_koreksi');valid['alasan']='Koreksi biaya sebagian HTTP'
        preview=expect(submit(client,source_path+'/ubah/pratinjau',dict(valid,aksi='periksa')),200).json()
        assert preview['can_save'] and all(x in preview['html'] for x in ('Rp161.000,00','Rp131.000,00','Pembayaran tercatat','Utang bruto pengganti','Utang bruto per penerima'))
        assert all_rows(admin)==before
        target_path=expect(submit(client,source_path+'/ubah',valid),303).headers['location'];target=UUID(target_path.rsplit('/',1)[-1])
        after=all_rows(admin);expect(submit(client,source_path+'/ubah',valid),303);assert all_rows(admin)==after
        html=expect(client.get(target_path),200).text
        assert 'Dibayar sebagian' in html and 'Rp20.000,00' in html and 'Rp131.000,00' in html and source_path in html and 'Versi saat pembayaran dicatat' in html
        assert all(x[-1]==0 for x in reports.pengakuan(a,DAY+timedelta(days=1))[1])
        print('PASS one correction303 and replay; detail A20+B111=131, original payment version link, root/leaf status and GLcontrol0',flush=True)
        paypath=target_path+'/item/1/bayar';h=expect(client.get(paypath),200).text
        p=inputs(h,('csrf','company','request_key'));p.update(tanggal=(DAY+timedelta(days=2)).isoformat(),rekening='1110',jumlah='10000');expect(submit(client,paypath,p),303)
        revpath=target_path+'/pembayaran/'+str(payment)+'/koreksi';h=expect(client.get(revpath),200).text
        p=inputs(h,('csrf','company','request_key'));p.update(tanggal=(DAY+timedelta(days=3)).isoformat(),alasan='Balik pembayaran HTTP sintetis');expect(submit(client,revpath,p),303)
        html=expect(client.get(target_path),200).text
        assert 'Rp151.000,00' in html and 'Rp40.000,00' in html and 'Versi saat pembalik dicatat' in html
        assert admin.execute('SELECT dokumen_id,urutan FROM lajur.pembayaran_item_biaya WHERE jurnal_id=%s',(payment,)).fetchone()==(source,1)
        with patch.dict(os.environ,{'LAJUR_KOREKSI_DOKUMEN_ENABLED':'0'}):expect(client.get('/health'),200);expect(client.get(target_path+'/ubah'),404);assert 'Rp151.000,00' in expect(client.get(target_path),200).text
        before=all_rows(admin)
        unknown='/biaya/dokumen/'+str(uuid4());expect(client.get(unknown+'/item/1/bayar'),404)
        unknown_rev=target_path+'/pembayaran/'+str(uuid4())+'/koreksi';expect(client.get(unknown_rev),404)
        # Validly shaped POSTs for absent targets receive structured404 instead of P0002/500.
        p=inputs(expect(client.get(target_path+'/item/1/bayar'),200).text,('csrf','company','request_key'));p.update(tanggal=DAY.isoformat(),rekening='1110',jumlah='1')
        expect(submit(client,unknown+'/item/1/bayar',p),404)
        p=inputs(expect(client.get(target_path+'/pembayaran/'+str(admin.execute('SELECT jurnal_id FROM lajur.pembayaran_item_biaya WHERE dokumen_id=%s AND jurnal_id<>%s ORDER BY tanggal DESC LIMIT 1',(source,payment)).fetchone()[0])+'/koreksi'),200).text,('csrf','company','request_key'));p.update(tanggal=DAY.isoformat(),alasan='Unknown payment probe')
        expect(submit(client,unknown_rev,p),404);assert all_rows(admin)==before
        print('PASS latest-version pay10/reverse original30 givesAP151, immutable anchor/audit links/flagoff; unknown GET/POST404 no500 or business mutation',flush=True)

if __name__=='__main__':checks()
