"""Pure form and fake-connection contract checks; no database or posting."""
import copy
from datetime import date
from decimal import Decimal
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import pengadaan67 as d


class Form:
    def __init__(self, pairs): self.pairs = pairs
    def multi_items(self): return self.pairs


def pairs(values):
    raw = values['raw']
    return ([(key,values[key]) for key in d.CONTROL]
            +[(key,value) for key,value in raw.items() if key!='item']
            +[(f'item.{index}.{key}',value) for index,row in enumerate(raw.get('item',[])) for key,value in row.items()])


def valid():
    values = d.initial(uuid4(), 'csrf')
    values['raw'].update(pemasok=str(uuid4()), tanggal='2026-12-08')
    values['raw']['item'][0].update(produk=str(uuid4()), nama='Bahan sintetis',
        produk_revisi='2', satuan='kg', harga='250000', jumlah='2')
    return values


class Result:
    def __init__(self, rows): self.rows = rows
    def fetchall(self): return self.rows
    def fetchone(self): return self.rows[0] if self.rows else None


class Connection:
    def __init__(self, *responses): self.responses=list(responses);self.calls=[]
    def execute(self, sql, params):
        self.calls.append((sql,params))
        return Result(self.responses.pop(0))


class GoodsInput(unittest.TestCase):
    def test_normalize_reuses_core_and_keeps_commercial_unknown_tax(self):
        values=valid(); values['raw']['item'][0].update(jumlah='0,125',harga='0')
        raw=d.normalize_input(values['raw'])
        self.assertEqual(raw['tujuan'],'stok')
        self.assertEqual(raw['item'][0]['jumlah'],'0.125')
        self.assertEqual(raw['item'][0]['harga'],'0')
        self.assertEqual(raw['item'][0]['mode_pajak'],'belum_ditetapkan')
        self.assertEqual(d.documents.commercial_totals(raw)['total_minor'],0)

    def test_requires_product_and_typed_positive_revision(self):
        for field,value in [('produk',''),('produk','notuuid'),('produk_revisi','0'),
                            ('produk_revisi',1),('produk_revisi','1.0')]:
            values=valid();values['raw']['item'][0][field]=value
            with self.subTest(field=field,value=value),self.assertRaises(d.Invalid) as ctx:
                d.normalize_input(values['raw'])
            self.assertEqual(ctx.exception.field,'item.0.'+field)

    def test_purpose_and_unrecognized_inventory_or_account_fields_rejected(self):
        for marker in ('aset',None,0,False):
            values=valid();values['raw']['tujuan']=marker
            with self.subTest(marker=marker),self.assertRaises(d.Invalid): d.normalize_input(values['raw'])
        for field in ('gudang','akun_persediaan','aset','jumlah_dasar'):
            values=valid();values['raw']['item'][0][field]='invalid'
            with self.subTest(field=field),self.assertRaises(d.Invalid):d.normalize_input(values['raw'])

    def test_unit_codes_are_canonical_not_display_labels(self):
        for unit in ('Kilogram','KG','kg per karung','kg;drop'):
            values=valid();values['raw']['item'][0]['satuan']=unit
            with self.subTest(unit=unit),self.assertRaises(d.Invalid):d.normalize_input(values['raw'])

    def test_asset_specific_fields_are_not_hidden_second_goods_contract(self):
        for field in ('jenis','merek','model','spesifikasi'):
            values=valid();values['raw']['item'][0][field]='Tidak dipakai'
            with self.subTest(field=field),self.assertRaises(d.Invalid) as ctx:
                d.normalize_input(values['raw'])
            self.assertEqual(ctx.exception.field,'item.0.'+field)

    def test_tax_modes_require_matching_uuid_pair_and_differ_from_unknown(self):
        for mode in d.TAX_MODES:
            values=valid();row=values['raw']['item'][0];row['mode_pajak']=mode
            if mode in ('termasuk','belum_termasuk'):
                row.update(pajak_id=str(uuid4()),versi_pajak=str(uuid4()))
            result=d.normalize_input(values['raw'])
            self.assertEqual(result['item'][0]['mode_pajak'],mode)
        for mode,tax,version in [('termasuk','',''),('belum_termasuk',str(uuid4()),''),
                                  ('tanpa_pajak',str(uuid4()),str(uuid4())),
                                  ('belum_ditetapkan','',str(uuid4()))]:
            values=valid();values['raw']['item'][0].update(mode_pajak=mode,pajak_id=tax,versi_pajak=version)
            with self.subTest(mode=mode),self.assertRaises(d.Invalid):d.normalize_input(values['raw'])

    def test_semantic_failure_preserves_all_input_for_recovery(self):
        values=valid();values['raw']['item'][0].update(harga='1.000,00',spesifikasi='Spesifikasi Ω\nbaris kedua')
        parsed=d.parse(Form(pairs(values)));before=copy.deepcopy(parsed)
        with self.assertRaises(d.Invalid):d.normalize_input(parsed['raw'])
        self.assertEqual(parsed,before)
        self.assertEqual(parsed['permintaan'],values['permintaan'])

    def test_forty_full_unicode_rows_with_invalid_values_are_not_discarded(self):
        values=valid();values['raw']['item']=[dict(d.blank_item(),spesifikasi='中'*1000,deskripsi='Ω'*1000) for _ in range(40)]
        result=d.parse(Form(pairs(values)))
        self.assertEqual(len(result['raw']['item']),40)
        self.assertEqual(result['raw']['item'][39]['spesifikasi'],'中'*1000)

    def test_duplicate_sparse_unknown_and_missing_fields_rejected(self):
        values=valid();form=pairs(values)
        bads=[form+[('company',values['company'])],
              [(key,value) for key,value in form if key!='item.0.harga'],
              [(key.replace('item.0.','item.1.'),value) for key,value in form],
              form+[('item.0.gudang',str(uuid4()))],form+[('tujuan_lama','aset')]]
        for bad in bads:
            with self.subTest(last=bad[-1][0]),self.assertRaises(d.Invalid):d.parse(Form(bad))

    def test_bounded_controls_and_no_implicit_status_action(self):
        for field,value in [('revisi','-1'),('revisi','2147483647'),('event','x'),
                            ('fingerprint','g'*64),('jenis','pembelian'),('aksi','setujui')]:
            values=valid();values[field]=value
            with self.subTest(field=field),self.assertRaises(d.Invalid):d.parse(Form(pairs(values)))

    def test_row_changes_copy_input_keep_nonce_and_never_persist(self):
        values=valid();values['aksi']='tambah_baris';values['fingerprint']='a'*64
        original=copy.deepcopy(values);result=d.edit_rows(d.parse(Form(pairs(values))))
        self.assertEqual(values,original)
        self.assertEqual(result['event'],original['event'])
        self.assertEqual(result['permintaan'],original['permintaan'])
        self.assertEqual(len(result['raw']['item']),2)
        self.assertEqual(result['raw']['item'][0],original['raw']['item'][0])
        self.assertEqual(result['fingerprint'],'')
        result['aksi']='hapus_baris.1';self.assertEqual(len(d.edit_rows(result)['raw']['item']),1)

    def test_nojs_choice_actions_are_bounded_and_leave_metadata_to_lookup(self):
        for action in ('pilih_produk.0','pilih_pajak.0'):
            values=valid();values['aksi']=action
            parsed=d.parse(Form(pairs(values)));result=d.edit_rows(parsed)
            self.assertEqual(result['raw'],parsed['raw']);self.assertEqual(result['aksi'],'simpan')
        values=valid();values['aksi']='pilih_produk.1'
        with self.assertRaises(d.Invalid):d.parse(Form(pairs(values)))

    def test_source_order_keeps_physical_rows_but_allows_explicit_tax_choice(self):
        record=dict(snapshot=dict(asal_penawaran={'versi':str(uuid4())}))
        for action in ('tambah_baris','hapus_baris.0','pilih_produk.0'):
            values=valid();values['aksi']=action
            with self.subTest(action=action),self.assertRaises(d.Invalid):d.edit_rows(values,record=record)
        values=valid();values['aksi']='pilih_pajak.0'
        self.assertEqual(d.edit_rows(values,record=record)['raw'],values['raw'])

    def test_source_conversion_has_no_client_items_or_supplier_override(self):
        values=valid();values.update(jenis='pesanan',sumber=str(uuid4()))
        values['raw']=dict(tujuan='stok',tanggal='08-12-2026',referensi='Sumber disetujui')
        parsed=d.parse(Form(pairs(values)))
        self.assertEqual(d.conversion_input(parsed['raw'])['tanggal'],'2026-12-08')
        for field,value in [('pemasok',str(uuid4())),('item',[d.blank_item()])]:
            bad=copy.deepcopy(values);bad['raw'][field]=value
            with self.subTest(field=field),self.assertRaises(d.Invalid):d.parse(Form(pairs(bad)))

    def test_initial_and_duplicate_do_not_mutate_or_reuse_document_identity(self):
        values=valid();snapshot=dict(isian=values['raw']);record=dict(snapshot=snapshot,revisi=3)
        original=copy.deepcopy(record)
        initial=d.initial(values['company'],'csrf',record=record)
        duplicate=d.duplicate_values(record)
        self.assertEqual(record,original)
        self.assertEqual(initial['revisi'],'3')
        self.assertNotEqual(duplicate['item'][0]['id'],record['snapshot']['isian']['item'][0]['id'])
        self.assertEqual(duplicate['item'][0]['produk'],record['snapshot']['isian']['item'][0]['produk'])
        self.assertNotIn('permintaan',duplicate)


class ReadAdapter(unittest.TestCase):
    def test_by_version_and_revision_read_exact_history_with_canonical_purpose(self):
        version,doc=uuid4(),uuid4()
        conn=Connection([],[])
        self.assertIsNone(d.by_version(conn,version));self.assertIsNone(d.get_revision(conn,doc,2))
        self.assertIn('WHERE v.id=%s AND '+d.PURPOSE,conn.calls[0][0])
        self.assertNotIn('LATERAL',conn.calls[0][0]);self.assertNotIn('ORDER BY revisi DESC',conn.calls[0][0])
        self.assertEqual(conn.calls[1][1],(doc,2));self.assertIn('v.revisi=%s',conn.calls[1][0])
        for revision in (0,-1,True,'2'):
            with self.subTest(revision=revision),self.assertRaises(d.Invalid):d.get_revision(Connection(),doc,revision)

    def test_request_status_is_goods_only_and_authenticated_actor_principal_bound(self):
        doc=uuid4();conn=Connection([(doc,)])
        self.assertEqual(d.request_status(conn,uuid4()),doc)
        self.assertIn(d.PURPOSE,conn.calls[0][0]);self.assertIn(d.RECEIPT_ACTOR,conn.calls[0][0])
        self.assertIsNone(d.request_status(Connection([]),uuid4()))

    def test_known_request_exact_payload_recovers_before_any_normalizer(self):
        values=valid();doc=uuid4();raw=copy.deepcopy(values['raw'])
        # Deliberately unnormalized strings prove this helper does not normalize.
        raw['tanggal']='08-12-2026';raw['item'][0]['jumlah']='2,00';values['fingerprint']='a'*64
        payload={**copy.deepcopy(raw),'_pratinjau':'a'*64}
        expected=dict(dokumen=str(doc),event=values['event'],basis_revisi=0,aksi='buat',
                      jenis='penawaran',isian=payload,sumber=None,alasan='',kontrak=65)
        conn=Connection([(doc,values['event'],expected,True)])
        with patch.object(d,'normalize_input',side_effect=AssertionError('must not normalize')):
            self.assertEqual(d.known_request(conn,doc,values,raw,'buat'),doc)
        self.assertNotIn('_pratinjau',raw)
        self.assertIn(d.PURPOSE,conn.calls[0][0]);self.assertIn(d.RECEIPT_ACTOR,conn.calls[0][0])

    def test_known_request_rejects_changed_body_fingerprint_actor_and_event(self):
        values=valid();doc=uuid4();raw=values['raw'];values['fingerprint']='a'*64
        expected=dict(dokumen=str(doc),event=values['event'],basis_revisi=0,aksi='buat',
                      jenis='penawaran',isian={**copy.deepcopy(raw),'_pratinjau':'a'*64},sumber=None,alasan='',kontrak=65)
        for change in ('raw','actor','event','source','reason','fingerprint'):
            stored=copy.deepcopy(expected);actor=True;event=values['event']
            if change=='raw':stored['isian']['item'][0]['harga']='different'
            elif change=='actor':actor=False
            elif change=='event':event=str(uuid4())
            elif change=='source':stored['sumber']=str(uuid4())
            elif change=='reason':stored['alasan']='other reason'
            elif change=='fingerprint':stored['isian']['_pratinjau']='b'*64
            with self.subTest(change=change),self.assertRaises(d.Invalid):
                d.known_request(Connection([(doc,event,stored,actor)]),doc,values,raw,'buat')
        self.assertIsNone(d.known_request(Connection([]),doc,values,raw,'buat'))

    def test_options_selected_metadata_is_bulk_not_forty_per_item_queries(self):
        values=valid();values['raw']['item']=[]
        products=[];taxes=[];units=[]
        for index in range(40):
            pid,tid,vid=uuid4(),uuid4(),uuid4();row=d.blank_item()
            row.update(produk=str(pid),pajak_id=str(tid));values['raw']['item'].append(row)
            products.append((pid,str(index),'Barang '+str(index),1,'kg',0))
            units.append((pid,'kg','Kilogram',1,1))
            taxes.append((tid,str(index),'Pajak '+str(index),vid,Decimal(12),'umum',date(2026,1,1),None))
        conn=Connection(products,units,taxes)
        with patch.object(d,'choices',return_value=dict(items=[],more=False,page=1)) as choose:
            result=d.options(conn,values)
        self.assertEqual(choose.call_count,4);self.assertEqual(len(conn.calls),3)
        self.assertEqual(len(conn.calls[0][1][0]),40)
        self.assertEqual(len(result['produk_per_item']),40);self.assertEqual(len(result['pajak_per_item']),40)
        for row in values['raw']['item']:
            self.assertEqual(result['produk_per_item'][row['id']]['selected_item']['value'],row['produk'])
            self.assertEqual(result['pajak_per_item'][row['id']]['selected_item']['value'],row['pajak_id'])

    def test_options_invalid_values_preserve_recovery_without_querying_wrong_tax_date(self):
        values=valid();values['raw']['tanggal']='invalid';values['raw']['pemasok']='invalid'
        values['raw']['item'][0].update(produk='invalid',pajak_id='invalid')
        before=copy.deepcopy(values);conn=Connection()
        with patch.object(d,'choices',return_value=dict(items=[],more=False,page=1)) as choose:
            result=d.options(conn,values)
        self.assertEqual(choose.call_count,2);self.assertEqual(conn.calls,[])
        self.assertEqual(result['pajak']['items'],[]);self.assertEqual(values,before)

    def test_options_each_dropdown_stays_twenty_with_selected_outside_base_page(self):
        values=valid();pid=values['raw']['item'][0]['produk']
        base=dict(items=[dict(value=str(uuid4()),label='Base') for _ in range(20)],more=True,page=1)
        conn=Connection([(pid,'SEL','Terpilih',2,'kg',0)],[(pid,'kg','Kilogram',1,1)])
        with patch.object(d,'choices',side_effect=[dict(items=[],more=False,page=1),base,dict(items=[],more=False,page=1),dict(items=[],more=False,page=1)]):
            result=d.options(conn,values)
        selected=result['produk_per_item'][values['raw']['item'][0]['id']]
        self.assertEqual(len(selected['items']),20);self.assertTrue(selected['more'])
        self.assertEqual(selected['selected_item']['value'],pid)
        self.assertEqual(selected['items'],base['items'])

    def test_get_purpose_requires_explicit_stock_and_does_not_coalesce_null(self):
        conn=Connection([]);self.assertIsNone(d.get(conn,uuid4()))
        sql=conn.calls[0][0]
        self.assertIn(d.PURPOSE,sql)
        self.assertNotIn("coalesce(v.snapshot->>'tujuan'",sql)

    def test_history_never_queries_history_for_wrong_purpose(self):
        conn=Connection([]);self.assertEqual(d.history(conn,uuid4()),[])
        self.assertEqual(len(conn.calls),1)

    def test_list_bounds_and_scopes_purpose(self):
        conn=Connection([]);self.assertEqual(d.listing(conn,'penawaran')['items'],[])
        self.assertIn(d.PURPOSE,conn.calls[0][0]);self.assertEqual(conn.calls[0][1][-2:],(21,0))
        for kwargs in (dict(size=True),dict(page=True),dict(size=500),dict(status='posting')):
            with self.subTest(kwargs=kwargs),self.assertRaises(d.Invalid):d.listing(Connection(),'penawaran',**kwargs)

    def test_product_lookup_uses_two_queries_not_per_item_and_no_stock_profile(self):
        product=uuid4();products=[(product,'SKU-QA','Beras sintetis',2,'kg',Decimal('10000'))]
        conn=Connection(products,[(product,'kg','Kilogram',1,1),(product,'karung','Karung',1,25)])
        result=d.choices(conn,'produk')
        self.assertEqual(len(conn.calls),2)
        self.assertEqual(result['items'][0]['units'][1],dict(code='karung',label='Karung',rs='1',rd='25'))
        self.assertEqual(result['items'][0]['revision'],'2')
        self.assertEqual(result['items'][0]['default_price'],'10000')
        sql=' '.join(call[0] for call in conn.calls)
        self.assertNotIn('profil_persediaan',sql);self.assertNotIn('saldo',sql)
        self.assertIn("p.jenis='barang'",sql);self.assertIn('p.dibeli',sql)

    def test_selected_product_keeps_choice_limit_twenty(self):
        products=[(uuid4(),str(n),'Barang'+str(n),1,'kg',0) for n in range(21)]
        selected=(uuid4(),'SEL','Barang terpilih',3,'kg',10)
        conn=Connection(products,[selected],[])
        result=d.choices(conn,'produk',selected=str(selected[0]))
        self.assertEqual(len(result['items']),20);self.assertTrue(result['more'])
        self.assertEqual(result['items'][0]['value'],str(selected[0]));self.assertEqual(len(conn.calls),3)

    def test_lookup_bounds_reject_before_any_query(self):
        for kwargs in (dict(page=True),dict(page=0),dict(page=10001),dict(q='x'*161),dict(selected='invalid')):
            conn=Connection()
            with self.subTest(kwargs=kwargs),self.assertRaises(d.Invalid):d.choices(conn,'produk',**kwargs)
            self.assertEqual(conn.calls,[])

    def test_tax_latest_effective_only_no_invoice_evidence_or_vat_account(self):
        tax,version=uuid4(),uuid4()
        conn=Connection([(tax,'VAT-QA','Pajak sintetis',version,Decimal('12'),'umum',date(2026,1,1),None)])
        result=d.choices(conn,'pajak',date='08-12-2026')
        self.assertEqual(result['items'][0]['version'],str(version));self.assertEqual(result['items'][0]['rate'],'12')
        sql,params=conn.calls[0]
        self.assertIn('ORDER BY x.mulai DESC LIMIT 1)v ON true',sql)
        self.assertIn("v.metode='umum'",sql);self.assertIn("v.perlakuan IN('terutang','nol')",sql)
        self.assertNotIn('v.akun',sql);self.assertNotIn('rekening',sql)
        self.assertEqual(params[:2],('2026-12-08','2026-12-08'))

    def test_empty_catalog_has_no_fallback(self):
        conn=Connection([])
        self.assertEqual(d.choices(conn,'pajak',date='2026-12-08')['items'],[])
        self.assertEqual(len(conn.calls),1)

    def test_store_reuses_one_common_writer_and_injects_fingerprint_only_into_payload(self):
        values=valid();values['fingerprint']='a'*64;original=copy.deepcopy(values)
        with patch.object(d.documents,'store',return_value='receipt') as common:
            self.assertEqual(d.store(None,uuid4(),values),'receipt')
        args,kwargs=common.call_args
        self.assertEqual(args[4],'buat');self.assertEqual(args[3]['_pratinjau'],'a'*64)
        self.assertEqual(kwargs,dict(source=None));self.assertEqual(values,original)

    def test_store_conversion_reuses_shared_source_writer(self):
        values=valid();source=uuid4();values.update(jenis='pesanan',sumber=str(source))
        values['raw']=dict(tujuan='stok',tanggal='2026-12-08',referensi='Konversi')
        with patch.object(d.documents,'store',return_value='receipt') as common:d.store(None,uuid4(),values)
        args,kwargs=common.call_args
        self.assertEqual(args[4],'pesan');self.assertEqual(set(args[3]),{'tujuan','tanggal','referensi'})
        self.assertEqual(kwargs,dict(source=source))


if __name__=='__main__':unittest.main()
