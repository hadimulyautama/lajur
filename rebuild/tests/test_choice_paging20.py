"""Read-only lookup boundary regressions; no database or financial writer."""
from contextlib import ExitStack,nullcontext
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from uuid import UUID
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import choice_paging,manufaktur,konversi_produk,saldo_awal,penawaran_read,penjualan_barang,tagihan47_read


def ident(n):return UUID(int=n)


def fixture(kind,n):
    key=str(3000+n)if kind in('equity','cost','ar','revenue')else ident(n)
    if kind=='warehouse':return(key,'G'+str(n),'Gudang '+str(n),'Lokasi '+str(n),True)
    if kind=='stock':return(key,'SKU'+str(n),'Barang '+str(n),'kg',True,True,'1300','Persediaan')
    if kind=='goods':return(key,'SKU'+str(n),'Barang '+str(n),'kg',True,2)
    if kind=='formula':return(key,'SKU'+str(n),'Formula '+str(n),2,dict(hasil_samping=[]))
    if kind=='cost':return(key,'Beban '+str(n))
    if kind in('equity','ar','revenue','customer'):return(key,'Pilihan '+str(n),True)
    if kind=='product':return(key,'SKU'+str(n),'Produk '+str(n),1,'kg',Decimal('100'),'Deskripsi',True,[dict(value='kg',label='Kilogram')])
    if kind=='tax':return(key,'PPN'+str(n),'Pajak '+str(n),Decimal('12'),date(2026,1,1),None,True,'terutang')
    raise AssertionError(kind)


class Cursor:
    def __init__(self,rows):self.rows=rows
    def fetchall(self):return self.rows


class Catalog:
    """Simulates SQL result windows only; it does not simulate RLS/eligibility."""
    def __init__(self,kind,count=41):self.kind=kind;self.rows=[fixture(kind,n)for n in range(1,count+1)];self.calls=[]
    def execute(self,sql,args):
        self.calls.append((sql,args))
        if sql.startswith(('SELECT k.produk_id,k.satuan','SELECT produk_id,satuan')):
            ids=args[0]
            return Cursor([(i,'g','Gram',Decimal('1000'),Decimal('1'))for i in ids]if self.kind=='stock'else[(i,'g')for i in ids])
        if 'LIMIT'in sql:
            assert 'LIMIT 21 OFFSET %s'in sql,sql
            offset=args[-1];return Cursor(self.rows[offset:offset+21])
        selected=args[0]if isinstance(args[0],(list,tuple))else[args[0]]
        return Cursor([fixture(self.kind,int(x)if isinstance(x,UUID)else int(x)-3000)for x in selected])


def read(kind,conn,*,page=1,selected=(),bounded=False):
    selected=list(selected)
    if kind in('warehouse','stock','equity'):
        return saldo_awal.choices(conn,{'warehouse':'gudang','stock':'barang','equity':'ekuitas'}[kind],selected=selected if kind=='stock'else selected[0]if selected else None,page=page,bounded=bounded)
    if kind in('goods','cost'):
        return (manufaktur.goods if kind=='goods'else manufaktur.accounts)(conn,page=page,selected=selected,bounded=bounded)
    if kind=='formula':
        with patch('app.konversi_samping_gate.supported',return_value=True):return konversi_produk.choices(conn,'formula',page=page,selected=str(selected[0])if selected else'',bounded=bounded)
    if kind in('customer','product','tax'):
        return penawaran_read.choices(conn,{'customer':'pelanggan','product':'produk','tax':'ppn'}[kind],selected=selected,page=page,bounded=bounded)
    return penjualan_barang.choices(conn,'piutang'if kind=='ar'else'pendapatan',selected=selected[0]if selected else None,page=page,bounded=bounded)


class LookupWindows(unittest.TestCase):
    kinds=('warehouse','stock','equity','goods','cost','formula','customer','product','tax','ar','revenue')
    def test_each_reader_pages20_plus_one_without_overlap_or_dropping_result20(self):
        for kind in self.kinds:
            for count in(20,21,40,41):
                with self.subTest(kind=kind,count=count):
                    c=Catalog(kind,count);one=read(kind,c,bounded=True);two=read(kind,c,page=2,bounded=True)
                    self.assertEqual(len(one['items']),20);self.assertEqual(one['more'],count>20)
                    self.assertEqual(len(two['items']),max(0,min(20,count-20)));self.assertEqual(two['more'],count>40)
                    ids=[r['value']for r in one['items']+two['items']];self.assertEqual(len(ids),len(set(ids)))
                    self.assertEqual(one['items'][-1]['value'],str(fixture(kind,20)[0]))
                    self.assertEqual(two['page'],2);self.assertEqual([args[-1]for sql,args in c.calls if'LIMIT'in sql],[0,20])
    def test_selected_outside_page_is_metadata_and_never_replaces_main_result20(self):
        for kind in self.kinds:
            with self.subTest(kind=kind):
                selected=fixture(kind,99)[0];c=Catalog(kind)
                bounded=read(kind,c,selected=[selected],bounded=True)
                self.assertEqual(len(bounded['items']),20);self.assertEqual(bounded['items'][-1]['value'],str(fixture(kind,20)[0]))
                self.assertEqual(bounded['selected_extra']['value'],str(selected));self.assertEqual(len(bounded['selected_extras']),1)
                ssr=read(kind,c,selected=[selected]);self.assertEqual(len(ssr['items']),21)
                self.assertIn(str(selected),[r['value']for r in ssr['items']]);self.assertNotIn('selected_extra',ssr)
    def test_selected_in_page_does_not_create_extra_or_duplicate_result(self):
        for kind in self.kinds:
            with self.subTest(kind=kind):
                result=read(kind,Catalog(kind),selected=[fixture(kind,10)[0]],bounded=True)
                self.assertEqual(len(result['items']),20);self.assertIsNone(result['selected_extra']);self.assertEqual(result['selected_extras'],[])
    def test_all_retained_form_rows_keep_units_revisions_tax_and_account_metadata(self):
        for kind in('stock','goods','customer','product','tax','cost'):
            with self.subTest(kind=kind):
                count=20 if kind=='cost' else 40;selected=[fixture(kind,n)[0]for n in range(100,100+count)]
                ssr=read(kind,Catalog(kind),selected=selected);bounded=read(kind,Catalog(kind),selected=selected,bounded=True)
                self.assertEqual(len(ssr['items']),20+count);self.assertEqual(len(bounded['items']),20);self.assertEqual(len(bounded['selected_extras']),count)
                for key in selected:self.assertIn(str(key),[r['value']for r in ssr['items']])
                extra=bounded['selected_extras'][0]
                if kind in('stock','goods'):self.assertIn('g',[r['code']for r in extra['units']])
                if kind=='product':self.assertEqual(extra['data']['revisi'],'1');self.assertEqual(extra['data']['satuan'],[dict(value='kg',label='Kilogram')])
                if kind=='tax':self.assertIn('12%',extra['label'])
    def test_selected_window_keeps_existing_inactive_caption(self):
        c=Catalog('warehouse');old=fixture('warehouse',99);original=c.execute
        def execute(sql,args):return Cursor([(*old[:-1],False)])if'WHERE id=%s'in sql else original(sql,args)
        c.execute=execute
        result=read('warehouse',c,selected=[old[0]],bounded=True);self.assertIn('Diarsipkan',result['selected_extra']['label'])
    def test_public_conversions_forward_bounded_into_stock_goods_accounts(self):
        for kind,obj,name in [('gudang',saldo_awal,'choices'),('barang',manufaktur,'goods'),('akun',manufaktur,'accounts')]:
            with self.subTest(kind=kind),patch.object(obj,name,return_value={})as reader:
                konversi_produk.choices(object(),kind,bounded=True);self.assertTrue(reader.call_args.kwargs['bounded'])
    def test_goods_invoice_lookup_keeps_multiple_revenue_selections_out_of_main_window(self):
        main=[dict(value=str(3000+n),label='Pendapatan '+str(n))for n in range(1,21)]
        c=Catalog('revenue')
        with patch.object(tagihan47_read.legacy,'choices',return_value=dict(items=main,page=1,more=True,selected_extras=[],selected_extra=None))as legacy:
            result=tagihan47_read.choices(c,'pendapatan',selected=['3098','3099'],bounded=True)
        self.assertEqual(len(result['items']),20);self.assertEqual(result['items'][-1]['value'],'3020');self.assertEqual([r['value']for r in result['selected_extras']],['3098','3099']);self.assertTrue(legacy.call_args.kwargs['bounded'])
    def test_shared_shape_preserves_prepend_ssr_but_bounds_lookup(self):
        main=[dict(value=str(n),label=str(n))for n in range(20)];extra=dict(value='99',label='Retained')
        self.assertEqual(choice_paging.choice_page(main,[extra],prepend=True)['items'][0],extra)
        self.assertEqual(choice_paging.choice_page(main,[extra],prepend=True,bounded=True)['items'],main)


class LookupHTTPCallers(unittest.TestCase):
    def test_every_existing_get_lookup_opts_into_bounded_without_changing_company_guard(self):
        from app import saldo_awal_web,transfer_web,manufaktur_web,konversi_web,penawaran_web,pemesanan_web,tagihan47_web,penjualan_barang_web
        active=(ident(1),ident(2),'synthetic');request=SimpleNamespace(cookies={},query_params={})
        cases=[(saldo_awal_web,'choices',saldo_awal,'choices','gudang'),(transfer_web,'choices',saldo_awal,'choices','gudang'),(manufaktur_web,'lookup',manufaktur,'goods','barang'),(konversi_web,'choices',konversi_produk,'choices','gudang'),(penawaran_web,'choices',penawaran_read,'choices','produk'),(pemesanan_web,'choices',pemesanan_web.reads,'choices','produk'),(tagihan47_web,'choices',tagihan47_read,'choices','produk'),(penjualan_barang_web,'choices',penjualan_barang,'choices','gudang')]
        for route,entry,helper,name,kind in cases:
            with self.subTest(route=route.__name__),ExitStack()as stack:
                stack.enter_context(patch.object(route,'_session'if route is tagihan47_web else'session_for',return_value=active))
                stack.enter_context(patch.object(route.web,'_principal',return_value=nullcontext(object())))
                company_guard=stack.enter_context(patch.object(route.web,'_check_company'))
                stack.enter_context(patch.object(route,'checked_json',side_effect=lambda request,active,value,*a:value))
                if hasattr(route,'available'):stack.enter_context(patch.object(route,'available',return_value=True))
                if route is tagihan47_web:
                    stack.enter_context(patch.object(route,'_present',return_value=True));stack.enter_context(patch.object(route,'_installed',return_value=True))
                reader=stack.enter_context(patch.object(helper,name,return_value=dict(items=[],page=2,more=False)))
                getattr(route,entry)(request,company=active[1],jenis=kind,q='Query',selected=str(ident(99)),page=2)
                self.assertTrue(reader.call_args.kwargs['bounded']);company_guard.assert_called_once_with(active,active[1])


if __name__=='__main__':unittest.main()
