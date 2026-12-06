"""Independent source-form DTO checks, no DB rights or HTTP/browser claims.

Executes unchanged source functions with real pure form/domain functions and one
synthetic facade transport response. Optional web/DB module imports are omitted.
"""
import ast
import importlib
import sys
import types
import unittest
from copy import deepcopy
from datetime import date,timedelta
from pathlib import Path
from uuid import UUID,uuid4

APP=Path(__file__).resolve().parents[2]/'app'
PACKAGE='qa_sales56_source_form'

def functions(path,names,namespace):
    tree=ast.parse(path.read_text(),filename=str(path))
    selected=[node for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))and node.name in names]
    assert {node.name for node in selected}==set(names)
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec'),namespace)

class NoSQL:
    def execute(self,*args,**kwargs):raise AssertionError('Form preparation must not issue SQL directly')

class SyntheticReadTransport:
    def __init__(self,details):self.details=details;self.calls=[]
    def request(self,conn,operation,values):
        assert operation=='rincian_sumber_tagihan53','Form preparation reached a non-source operation'
        self.calls.append((operation,deepcopy(values)))
        return self.details

class ShipmentFormQA(unittest.TestCase):
    def setUp(self):
        self.original={k:v for k,v in sys.modules.items()if k==PACKAGE or k.startswith(PACKAGE+'.')}
        package=types.ModuleType(PACKAGE);package.__path__=[str(APP)];sys.modules[PACKAGE]=package
        domain=importlib.import_module(PACKAGE+'.penjualan_kontrak47')
        commercial=importlib.import_module(PACKAGE+'.penawaran_form')
        parse_date=importlib.import_module(PACKAGE+'.isian_tanggal').parse
        form=types.ModuleType(PACKAGE+'.tagihan47_form')
        form.__dict__.update(deepcopy=deepcopy,date=date,timedelta=timedelta,uuid4=uuid4,domain=domain,commercial_form=commercial,parse_date=parse_date)
        functions(APP/'tagihan47_form.py',('_blank','_duplicate','initial'),form.__dict__)
        sys.modules[PACKAGE+'.tagihan47_form']=form
        self.domain=domain;self.form=form
        self.order=uuid4();self.old_item=uuid4();self.product=uuid4();self.company=uuid4();self.tax_old=uuid4();self.tax_actual=uuid4()
        self.versions=[uuid4(),uuid4()];self.roots=[uuid4(),uuid4()]
        orderraw=dict(pelanggan=str(uuid4()),tanggal='2026-12-01',jatuh_tempo='2026-12-30',termin='30 hari',referensi='REF-SUMBER',harga_termasuk_pajak=True,pesan='Pesan sumber',item=[])
        rawitem=dict(id=str(self.old_item),produk=str(self.product),produk_revisi='7',deskripsi='Barang sumber',jumlah='100',satuan='kg',harga='12345.67',diskon_jenis='nominal',diskon='1000',versi_ppn=str(self.tax_old))
        orderraw['item']=[deepcopy(rawitem)]
        self.details=dict(pesanan=dict(id=str(self.order),versi_id=str(uuid4()),revisi=4,nomor='PS-LAMA',status='open',pembayaran=[{'jumlah_minor':999}],snapshot=dict(isian=orderraw)),pengiriman=[])
        for ix,qty in enumerate(('0.000001','2.5')):
            self.details['pengiriman'].append(dict(id=str(self.versions[ix]),akar=str(self.roots[ix]),nomor='SJ-'+str(ix),tanggal='2026-12-05',jatuh_tempo='2026-12-20',jumlah_tersisa=qty,akun_pendapatan='4100',neto_tersisa_minor=101+ix,ppn_tersisa_minor=11+ix,item_pesanan=str(self.old_item),isian_item=deepcopy(rawitem),snapshot=dict(pajak47=dict(pajak=dict(versi_id=str(self.tax_actual)),neto_minor=101+ix,ppn_minor=11+ix))))
        self.transport=SyntheticReadTransport(self.details)
        self.module=types.ModuleType(PACKAGE+'.tagihan47_read');self.module.__package__=PACKAGE
        self.module.__dict__.update(UUID=UUID,Invalid=domain.Invalid,deepcopy=deepcopy,api=self.transport,legacy=types.SimpleNamespace(today=lambda:date(2026,12,6)))
        functions(APP/'tagihan47_read.py',('_uuid','values_from_shipments'),self.module.__dict__)
        self.active=(uuid4(),self.company,'hash');self.request=types.SimpleNamespace(cookies={'lajur_csrf':'csrf-current'})
    def tearDown(self):
        for key in list(sys.modules):
            if key==PACKAGE or key.startswith(PACKAGE+'.'):sys.modules.pop(key,None)
        sys.modules.update(self.original)
    def build(self,versions=None):return self.module.values_from_shipments(NoSQL(),versions or self.versions,self.active,self.request)
    def test_exact_versions_remaining_six_decimal_quantity_and_frozen_master_survive(self):
        old=deepcopy(self.details);values=self.build();raw=values['raw']
        self.assertEqual(self.transport.calls,[('rincian_sumber_tagihan53',dict(ids=self.versions))])
        self.assertEqual([x['pengiriman']for x in raw['sumber']],[str(x)for x in self.versions])
        self.assertNotEqual(raw['sumber'][0]['pengiriman'],str(self.roots[0]))
        self.assertEqual([x['jumlah']for x in raw['item']],['0.000001','2.5'])
        self.assertEqual([x['jumlah']for x in raw['sumber']],['0.000001','2.5'])
        for row,account,source in zip(raw['item'],raw['akun_pendapatan'],raw['sumber']):
            self.assertEqual(row['produk_revisi'],'7');self.assertEqual(row['produk'],str(self.product))
            self.assertEqual(row['diskon'],'1000')  # source agreement retained; server carries actual remaining money
            self.assertEqual(row['id'],account['item']);self.assertEqual(row['id'],source['item'])
            self.assertEqual(account['akun'],'4100')
        self.assertEqual(self.details,old)
    def test_actual_handover_tax_version_replaces_order_estimate_not_current_catalog(self):
        values=self.build();raw=values['raw']
        self.assertEqual([x['versi_ppn']for x in raw['item']],[str(self.tax_actual)]*2)
        self.assertNotEqual(raw['item'][0]['versi_ppn'],str(self.tax_old))
        self.assertEqual(raw['tanggal_pajak'],'');self.assertEqual(raw['kejadian_pajak'],'')
        self.assertEqual(values['_source_details']['pengiriman'][0]['neto_tersisa_minor'],101)
        self.assertEqual(values['_source_details']['pengiriman'][0]['ppn_tersisa_minor'],11)
        self.assertNotIn('neto_minor',raw);self.assertNotIn('ppn_minor',raw)
    def test_legacy_handover_without_tax_snapshot_clears_estimated_order_tax(self):
        self.details['pengiriman'][0]['snapshot']={}
        values=self.build()
        self.assertEqual(values['raw']['item'][0]['versi_ppn'],'')
        self.assertEqual(values['raw']['item'][1]['versi_ppn'],str(self.tax_actual))
    def test_new_form_identities_payments_and_stale_fingerprint_not_copied_or_written(self):
        before=deepcopy(self.details);one=self.build();two=self.build()
        for values in(one,two):
            raw=values['raw']
            self.assertEqual(values['company'],str(self.company));self.assertEqual(values['csrf'],'csrf-current')
            self.assertEqual((values['revisi'],values['mode_aksi'],values['fingerprint']),('0','buat',''))
            self.assertEqual(raw['alokasi_dp'],[]);self.assertEqual(raw['gudang'],'');self.assertEqual(raw['akun_piutang'],'')
            self.assertEqual(raw['mode'],'dari_pengiriman')
            self.assertFalse({'nomor','status','pembayaran','jurnal','penerimaan_minor'}&raw.keys())
            self.assertTrue(all(x['id']!=str(self.old_item)for x in raw['item']))
        self.assertNotEqual(one['ident'],two['ident']);self.assertNotEqual(one['permintaan'],two['permintaan'])
        self.assertTrue(set(x['id']for x in one['raw']['item']).isdisjoint(x['id']for x in two['raw']['item']))
        self.assertEqual(self.details,before)
        self.assertEqual(len(self.transport.calls),2)  # read DTO only; no writer or draft adoption
    def test_expired_due_is_cleared_and_source_dates_are_not_backdated(self):
        for source in self.details['pengiriman']:source.update(tanggal='2026-12-08',jatuh_tempo='2026-12-08')
        values=self.build();self.assertEqual(values['raw']['tanggal'],'2026-12-08');self.assertEqual(values['raw']['jatuh_tempo'],'2026-12-08')
        for source in self.details['pengiriman']:source.update(tanggal='2026-12-01',jatuh_tempo='2026-12-03')
        values=self.build();self.assertEqual(values['raw']['tanggal'],'2026-12-06');self.assertEqual(values['raw']['jatuh_tempo'],'')
    def test_duplicate_source_uuid_spelling_is_rejected_before_transport(self):
        with self.assertRaises(self.domain.Invalid):self.build([str(self.versions[0]),str(self.versions[0]).upper()])
        self.assertEqual(self.transport.calls,[])

if __name__=='__main__':unittest.main(verbosity=2)
