"""Adapter and successful-control regressions; database QA remains independent."""
import sys,unittest,contextlib
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from starlette.datastructures import FormData
import psycopg
from app import konversi_produk as old,konversi_samping as domain,konversi_tampilan as view
from test_konversi_produk import seed

def values():
    v=seed();v.update(kontrak=domain.CONTRACT,dasar_alokasi='Dasar QA sesuai kebijakan contoh',samping=[dict(produk=str(uuid4()),satuan='kg',jumlah='1',nilai='15000')]);return v

def encoded(v):
    out=[(n,v[n]) for n in old.FIELDS]
    out.extend((n,v[n]) for n in ('kontrak','dasar_alokasi') if n in v)
    for prefix,keys in old.ALL_ROW_FIELDS.items():out.extend((prefix+'_'+k,r[k]) for r in v.get(prefix,[]) for k in keys)
    return FormData(out)

class Conn:
    def __init__(self,*results):self.results=list(results);self.calls=[];self.transactions=[];self.rolled_back=False
    @contextlib.contextmanager
    def transaction(self):
        self.transactions.append('begin')
        try:yield
        except BaseException:self.rolled_back=True;self.transactions.append('rollback');raise
        else:self.transactions.append('complete')
    def execute(self,q,args):
        self.calls.append((q,args));result=self.results.pop(0)
        if isinstance(result,BaseException):raise result
        if 'kutip_biaya' in q and len(self.calls)>1:assert self.rolled_back
        return type('Cursor',(),dict(fetchone=lambda x:result))()

class SampingChecks(unittest.TestCase):
    def test_new_fields_preserved_and_zero_is_explicit(self):
        v=values();v['samping'][0].update(jumlah='0',nilai='0');raw=old.form_values(encoded(v));rows,basis=domain.output_parameters(raw)
        self.assertEqual(rows[0]['jumlah'],'0');self.assertEqual(rows[0]['nilai'],0);self.assertEqual(basis,v['dasar_alokasi'])
    def test_blank_allocation_is_not_zero(self):
        v=values();v['samping'][0]['nilai']=''
        with self.assertRaises(domain.AllocationInvalid):domain.output_parameters(v)
    def test_zero_quantity_positive_allocation_rejected(self):
        v=values();v['samping'][0]['jumlah']='0'
        with self.assertRaises(domain.AllocationInvalid):domain.output_parameters(v)
    def test_positive_quantity_zero_cost_explicit_allowed(self):
        v=values();v['samping'][0]['nilai']='0';self.assertEqual(domain.output_parameters(v)[0][0]['nilai'],0)
    def test_duplicate_main_or_side_rejected(self):
        for which in ('main','side'):
            v=values()
            if which=='main':v['samping'][0]['produk']=v['produk']
            else:v['samping'].append(dict(v['samping'][0]))
            with self.assertRaises(domain.AllocationInvalid):domain.output_parameters(v)
    def test_basis_required_and_escaped_later(self):
        v=values();v['dasar_alokasi']=''
        with self.assertRaises(domain.AllocationInvalid):domain.output_parameters(v)
    def test_seven_decimal_and_fractional_minor_rejected(self):
        for key,value in (('jumlah','0,0000001'),('nilai','0,001'),('nilai','-1'),('nilai','NaN')):
            v=values();v['samping'][0][key]=value
            with self.assertRaises(domain.AllocationInvalid):domain.output_parameters(v)
    def test_one_cent_preserved_without_float(self):
        v=values();v['samping'][0]['nilai']='0,01';self.assertEqual(domain.output_parameters(v)[0][0]['nilai'],1)
    def test_partial_quote_has_no_save_fingerprint(self):
        v=values();v['samping'][0]['nilai']='';c=Conn((dict(partial=True,kind='biaya',posting_ready=False),))
        snap,fp=domain.preview(c,uuid4(),v);self.assertTrue(snap['partial']);self.assertEqual(fp,'');self.assertIn('kutip_biaya_konversi30',c.calls[0][0]);self.assertEqual(len(c.calls),1)
    def test_sql_allocation_error_rolls_back_savepoint_before_quote(self):
        v=values();c=Conn(psycopg.errors.InvalidParameterValue('alokasi invalid'),(dict(partial=True,kind='biaya',posting_ready=False),))
        snap,fp=domain.preview(c,uuid4(),v);self.assertTrue(c.rolled_back);self.assertTrue(snap['partial']);self.assertEqual(fp,'');self.assertEqual(len(c.calls),2)
    def test_complete_preview_uses_new_api_only(self):
        c=Conn((dict(total_hasil=100), 'a'*64));row=domain.preview(c,uuid4(),values());self.assertEqual(row[1],'a'*64);self.assertIn('snapshot_konversi30',c.calls[0][0]);self.assertEqual(c.transactions,['begin','complete'])
    def test_legacy_form_does_not_upgrade(self):
        v=seed();out=old.form_values(encoded(v));self.assertNotIn('kontrak',out)
        c=Conn((dict(total_hasil=1),'b'*64));old.preview(c,uuid4(),out);self.assertIn('snapshot_konversi29',c.calls[0][0]);self.assertNotIn('snapshot_konversi30',c.calls[0][0])
    def test_contract_unknown_or_implicit_side_rejected(self):
        v=values();v['kontrak']='other'
        with self.assertRaises(old.Invalid):old.form_values(encoded(v))
        del v['kontrak']
        with self.assertRaises(old.Invalid):old.form_values(encoded(v))
    def test_unbalanced_rows_rejected(self):
        data=list(encoded(values()).multi_items());data.append(('samping_nilai','0'))
        with self.assertRaises(old.Invalid):old.form_values(FormData(data))
    def test_paused_new_mode_disables_only_new_form(self):
        from app import konversi_web,konversi_samping_gate
        with patch.object(konversi_web.gate,'writable',return_value=True),patch.object(konversi_samping_gate,'configured',return_value=False):
            self.assertFalse(konversi_web.form_writable(values()));self.assertTrue(konversi_web.form_writable(seed()))
    def test_enabled_flag_without_migration_fails_ready(self):
        from app import konversi_gate,konversi_samping_gate,penjualan_barang_gate
        with patch.object(penjualan_barang_gate,'installed',return_value=False),patch.object(penjualan_barang_gate,'configured',return_value=False),patch.object(konversi_samping_gate,'configured',return_value=True),patch.object(konversi_samping_gate,'installed',return_value=False):
            self.assertFalse(konversi_gate.ready(None))

    def test_recovery_single_scalars_and_exact_side_order(self):
        v=values();v['samping'].append(dict(produk=str(uuid4()),satuan='kg',jumlah='0',nilai='0'))
        class Controls(HTMLParser):
            def __init__(self):super().__init__();self.fields=[];self.frames=[];self.templates=0
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if tag=='template':self.templates+=1
                if tag=='fieldset':self.frames.append('disabled' in a or any(self.frames))
                if not self.templates and not any(self.frames) and tag in ('input','select','textarea') and a.get('name') and 'disabled' not in a:self.fields.append((a['name'],a.get('value','')))
            def handle_endtag(self,tag):
                if tag=='fieldset':self.frames.pop()
                if tag=='template':self.templates-=1
        parser=Controls();parser.feed(view.editor(uuid4(),v,uncertain=True));fields=parser.fields
        for name in (*old.FIELDS,'kontrak','dasar_alokasi'):
            self.assertEqual(sum(k==name for k,_ in fields),1,name)
        for key in ('produk','jumlah','satuan','nilai'):self.assertEqual([val for name,val in fields if name=='samping_'+key],[r[key] for r in v['samping']])
    def test_allocation_text_is_escaped(self):
        v=values();v['dasar_alokasi']='<img onerror=alert(1)>'
        html=view.editor(uuid4(),v);self.assertNotIn('<img onerror=',html);self.assertIn('&lt;img',html)
    def test_blocked_stale_form_retains_side_rows_basis_and_version(self):
        v=values();v['samping'][0].update(jumlah='1,234567',nilai='15000,01');v['dasar_alokasi']='Dasar <QA>'
        html=view.editor(uuid4(),v,recipe=dict(blocked=True,reason='Dijeda',version=2),preserve_inputs=True,error='Periksa lagi')
        for value in ('1,234567','15000,01','Dasar &lt;QA&gt;','versi 1; formula saat ini: versi 2','Hasil samping aktual yang belum tersimpan'):self.assertIn(value,html)
        self.assertNotIn('<form ',html);self.assertNotIn('data-save',html)

    def test_partial_ssr_never_claims_posted_or_main_cost(self):
        s=dict(partial=True,total_hasil=6000000,total_bahan=5500000,total_biaya=500000,metode='FIFO',gudang=dict(kode='QA',nama='Gudang'),bahan=[],biaya=[],allocation_error='Isi alokasi')
        html=view.impact(s);self.assertIn('Alokasi hasil belum lengkap',html);self.assertNotIn('Jurnal tercatat',html);self.assertNotIn('Hasil utama</h3>',html)

if __name__=='__main__':unittest.main()
