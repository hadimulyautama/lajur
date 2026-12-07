"""PPN recurring transport/presentation contracts only; no tax calculation or DB."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode
from uuid import UUID
import json,shutil,subprocess,sys,unittest
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_berulang58_form as form,biaya_berulang58_read as read,biaya_berulang58_tampilan as view
from app.dokumen_biaya_interaksi import FORM_BEHAVIOR
ROOT='10000000-0000-0000-0000-000000000001';PERSON='20000000-0000-0000-0000-000000000001';TAX='30000000-0000-0000-0000-000000000001'


def values():return dict(mulai='2027-01-31',interval_bulan='1',selesai='',tanpa_akhir='1',referensi='Sewa kantor',terapkan_tertunda='',items=[dict(penerima=PERSON,uraian='Sewa',akun_beban='6101',jumlah='100.50',tag=['kantor'],tempo_hari='7',**form.COMPAT)])
def tax_values(mode='belum_termasuk'):
    value=values();value['items'][0].update(mode_pajak=mode,pajak_id=TAX,kredit_ppn='masukan');return value

def encoded(value):
    result=[(k,v)for k,v in value.items()if k!='items']+list(dict(csrf='token',company=ROOT,request_key=PERSON,revisi='0',ui_pembayaran='{}',aksi='periksa').items())
    for i,row in enumerate(value['items'],1):result.extend(('item['+str(i)+']['+k+']',','.join(v)if k=='tag'else v)for k,v in row.items())
    return urlencode(result).encode('ascii')

class Tags(HTMLParser):
    def __init__(self,html):super().__init__();self.tags=[];self.words=[];self.feed(html)
    def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))
    def handle_data(self,data):self.words.append(data)


class RecurringTax70(unittest.TestCase):
    def render(self,value=None,allow_tax=False,choices=None):
        return form.render_editor(SimpleNamespace(cookies={'lajur_csrf':'token'}),(PERSON,ROOT,'hash'),ROOT,PERSON,0,value or values(),choices,error='',allow_tax=allow_tax)
    def test_legacy_all_no_tax_keeps_exact_58_payload_even_with_empty_new_select(self):
        for new in(False,True):
            value=values()
            if new:value['items'][0]['pajak_id']=''
            raw=form.normalize(value)
            self.assertEqual(set(raw),{'mulai','interval_bulan','selesai','tanpa_akhir','referensi','terapkan_tertunda','item'})
            self.assertEqual(set(raw['item'][0]),{'penerima','uraian','akun_beban','jumlah','tag','tempo_hari','mode_bayar','mode_pajak'})
            self.assertNotIn('kontrak',raw);self.assertNotIn('kredit_ppn',raw['item'][0])
    def test_mixed_template_has_integer59_and_only_tax_items_have_ten_fields(self):
        value=tax_values();value['items'].append(deepcopy(values()['items'][0]));before=deepcopy(value)
        raw=form.normalize(value)
        self.assertEqual(raw['kontrak'],59);self.assertIs(type(raw['kontrak']),int)
        self.assertEqual(len(raw['item'][0]),10);self.assertEqual(len(raw['item'][1]),8)
        self.assertEqual(raw['item'][0]['pajak_id'],TAX);self.assertNotIn('versi_pajak',raw['item'][0]);self.assertEqual(value,before)
        for mode in('termasuk','belum_termasuk'):
            raw=form.normalize(tax_values(mode));self.assertEqual(raw['item'][0]['mode_pajak'],mode)
    def test_tax_master_and_credit_required_without_forged_rates_versions_or_header(self):
        for key,bad in(('pajak_id',''),('pajak_id','invalid'),('kredit_ppn',''),('kredit_ppn','auto'),('versi_pajak',TAX),('mode_bayar','langsung')):
            value=tax_values();value['items'][0][key]=bad
            with self.subTest(key=key,bad=bad),self.assertRaises(form.DokumenTidakValid):form.normalize(value)
        for key in('tarif','akun_pajak','snapshot'):
            value=tax_values();value['items'][0][key]='forged'
            with self.assertRaises(form.DokumenTidakValid):form.normalize(value)
        with self.assertRaises(form.DokumenTidakValid):form.read_body(encoded(tax_values())+b'&kontrak=59')
        value=tax_values();value['referensi']=''
        with self.assertRaises(form.DokumenTidakValid):form.normalize(value)
    def test_decoder_keeps_partial_tax_selection_but_rejects_no_tax_stale_values(self):
        value=tax_values();value['items'][0]['pajak_id']=''
        parsed,context=form.read_body(encoded(value));self.assertEqual(parsed['items'][0]['mode_pajak'],'belum_termasuk')
        with self.assertRaises(form.DokumenTidakValid):form.normalize(parsed)
        value=tax_values();value['items'][0]['mode_pajak']='tanpa_pajak'
        with self.assertRaises(form.DokumenTidakValid):form.read_body(encoded(value))
        value=tax_values();parsed,context=form.read_body(encoded(value))
        self.assertEqual(parsed['items'][0]['pajak_id'],TAX);self.assertEqual(parsed['items'][0]['versi_pajak'],'')
    def test_gated_controls_use_master_key_and_preserve_disabled_existing_intent(self):
        html=self.render(tax_values(),allow_tax=True,choices={'pajak_berulang':[(TAX,'PPN <beli>')]})
        tags=Tags(html).tags;selects={a['name']:a for t,a in tags if t=='select'}
        self.assertIn('item[1][pajak_id]',selects);self.assertIn('item[1][mode_pajak]',selects);self.assertIn('item[1][kredit_ppn]',selects)
        self.assertNotIn('item[1][versi_pajak]',selects);self.assertIn('PPN &lt;beli&gt;',html)
        self.assertIn('data-tax-master="1"',html);self.assertIn('bukan nomor atau validasi Faktur Pajak',html)
        self.assertIn('tanggal kejadian terjadwal, bukan tanggal Sistem memproses',html)
        blocked=self.render(tax_values(),choices={});self.assertIn('<fieldset class="biaya-form-fields" disabled>',blocked)
        self.assertIn('Pengaturan PPN jadwal ini tetap tersimpan',blocked);self.assertIn('value="'+TAX+'" selected',blocked)
        self.assertNotIn('data-tax-master="1"',self.render(choices={}))
    def test_tax_shell_ids_labels_and_old_preview_selection_remain_intact(self):
        shell=self.render(allow_tax=True);loaded=self.render(allow_tax=True,choices={})
        self.assertIn('<fieldset class="biaya-form-fields" disabled>',shell)
        shellids={a['id']for t,a in Tags(shell).tags if'id'in a};loadedids={a['id']for t,a in Tags(loaded).tags if'id'in a}
        self.assertFalse(shellids&loadedids)
        for tag,attrs in Tags(loaded).tags:
            if tag=='label'and'for'in attrs:self.assertIn(attrs['for'],loadedids)
        self.assertIn('value="simpan_jadwal" data-save-direct',loaded)
    def test_reverse_adapter_preserves_tax_intent_without_putting_contract_on_form(self):
        row=form.normalize(tax_values());before=deepcopy(row)
        editable=read.values_from(row)
        self.assertNotIn('kontrak',editable);self.assertEqual(editable['items'][0]['pajak_id'],TAX)
        self.assertEqual(editable['items'][0]['kredit_ppn'],'masukan');self.assertEqual(editable['items'][0]['mode_pajak'],'belum_termasuk')
        self.assertEqual(form.normalize(editable),row);self.assertEqual(row,before)
    def test_template_detail_and_list_do_not_claim_raw_amount_is_gross_or_historical_tax(self):
        schedule=form.normalize(tax_values());schedule.update(akar_id=ROOT,nomor='BB-2027-1',aksi='buat',aktif=True)
        state=dict(jadwal=schedule,status='aktif',ordinal_berhasil=0,ordinal_berikutnya=1,tanggal_berikutnya='2027-01-31')
        html=view.detail_panel(state);self.assertIn('Nominal isian setiap kejadian',html)
        self.assertIn('Aturan PPN jadwal: Harga belum termasuk PPN',html);self.assertIn('Catat sebagai PPN Masukan',html)
        self.assertIn('instruksi jadwal',html);self.assertIn('snapshot yang sudah dicatat',html)
        listing=view.list_panel([state]);self.assertIn('data-label="Nominal isian per kejadian"',listing)
        self.assertIn('belum tentu total utang',listing);self.assertNotIn('bayar sekarang dan pajak belum termasuk',listing)
    def test_shared_js_root_selector_does_not_reinterpret_ordinary_version_id(self):
        node=shutil.which('node')
        if not node:self.skipTest('Node unavailable')
        script=FORM_BEHAVIOR.split('<script>')[1].split('</script>')[0]
        selector=script[script.index('   const taxKey='):script.index('   const meta=')]
        behavior=script[script.index('   const taxMode='):script.index("   row.addEventListener('change'")]
        source="const results=[];for(const master of ['','1']){const form={dataset:{taxMaster:master}};"+selector+"const fields={mode_pajak:{value:'tanpa_pajak',addEventListener(n,fn){this.change=fn}},versi_pajak:{value:'old-version'},pajak_id:{value:'master-root'},kredit_ppn:{value:'masukan'}},row={},control=(r,n)=>fields[n];"+behavior+"fields.mode_pajak.change();results.push({master,taxKey,version:fields.versi_pajak.value,root:fields.pajak_id.value,credit:fields.kredit_ppn.value});fields.mode_pajak.value='termasuk';fields.mode_pajak.change();results.push({restored:fields[taxKey].value});}console.log(JSON.stringify(results));"
        result=subprocess.run([node],input=source,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr);data=json.loads(result.stdout)
        self.assertEqual(data[0],dict(master='',taxKey='versi_pajak',version='',root='master-root',credit=''))
        self.assertEqual(data[1],dict(restored='old-version'))
        self.assertEqual(data[2],dict(master='1',taxKey='pajak_id',version='old-version',root='',credit=''))
        self.assertEqual(data[3],dict(restored='master-root'))

    def test_current_tax_name_enrichment_is_one_bounded_company_lookup_not_snapshot(self):
        conn=Mock();raw=form.normalize(tax_values());before=deepcopy(raw)
        conn.execute.return_value.fetchone.return_value=({PERSON:dict(nama='Pemasok',aktif=True)},{'6101':dict(nama='Sewa',aktif=True)},{TAX:dict(kode='PPN',nama='PPN beli kini',aktif=False)})
        state=read._current_labels(conn,dict(jadwal=raw))
        self.assertEqual(state['labels_basis'],'master_saat_ini')
        self.assertEqual(state['jadwal']['item'][0]['pajak_label'],'PPN · PPN beli kini · nonaktif')
        self.assertEqual(raw,before);self.assertFalse(state['jadwal']['item'][0]['pajak_aktif'])
        query,args=conn.execute.call_args.args
        self.assertIn('p.perusahaan_id=scope.perusahaan_id',query);self.assertEqual(args[-1],[TAX])
        self.assertEqual(query.count('%s'),len(args));conn.execute.assert_called_once()
        self.assertEqual(form.normalize(read.values_from(state['jadwal'])),raw)
        conn.execute.return_value.fetchone.return_value=({}, {}, {})
        missing=read._current_labels(conn,dict(jadwal=raw))['jadwal']['item'][0]
        self.assertEqual(missing['pajak_label_status'],'tidak_tersedia')
        self.assertIn('Pajak tidak tersedia',missing['pajak_label'])

    def test_failed_tax_event_has_specific_reason_and_correction_path(self):
        raw=form.normalize(tax_values());raw.update(akar_id=ROOT,nomor='BB-2027-1',aksi='buat',aktif=True)
        event=dict(jenis='gagal',alasan='pajak',ordinal=1,tanggal='2027-01-31',waktu='2027-02-10T00:00:00Z')
        state=dict(jadwal=raw,status='tertahan',pelaksanaan_terakhir=event)
        html=view.detail_panel(state,events=[event])
        self.assertIn('Pengaturan pajak belum sesuai untuk tanggal kejadian',html)
        self.assertIn('Buka Ubah jadwal',html);self.assertIn('href="/biaya/berulang/'+ROOT+'/ubah"',html)
        self.assertNotIn('Penyebab perlu diperiksa.',html)

if __name__=='__main__':unittest.main()
