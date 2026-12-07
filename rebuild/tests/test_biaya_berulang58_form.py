"""Synthetic form/HTML contracts only; no database, worker or posting."""
from copy import deepcopy
from datetime import datetime,timezone
from unittest.mock import patch
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_berulang58_form as form

ROOT='10000000-0000-0000-0000-000000000001'
PERSON='20000000-0000-0000-0000-000000000001'
KEY='30000000-0000-0000-0000-000000000001'
COMPANY='40000000-0000-0000-0000-000000000001'


def pairs(count=1):
    result=list(dict(mulai='2026-12-31',interval_bulan='1',selesai='',tanpa_akhir='1',referensi='Sewa <bulanan>',csrf='csrf-token',company=COMPANY,request_key=KEY,revisi='0',ui_pembayaran='{}',aksi='periksa',q='').items())
    for i in range(1,count+1):
        row=dict(penerima=PERSON,uraian='Sewa '+str(i),akun_beban='6101',jumlah='100.50',tag='operasi, kantor',tempo_hari='30',**form.COMPAT)
        result.extend(('item['+str(i)+']['+k+']',v)for k,v in row.items())
    return result


def decode(data=None):return form.read_body(urlencode(pairs()if data is None else data).encode('ascii'))


class Markup(HTMLParser):
    def __init__(self,html):super().__init__();self.tags=[];self.feed(html)
    def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))


class RecurringExpenseForm(unittest.TestCase):
    def test_raw_values_and_closed_sql_payload_are_separate(self):
        values,context=decode();self.assertEqual(values['items'][0]['tempo_hari'],'30')
        self.assertEqual(values['items'][0]['jumlah'],'100.50')
        self.assertEqual(context['request_key'],KEY)
        normalized=form.normalize(values)
        self.assertNotIn('items',normalized);self.assertNotIn('company',normalized)
        item=normalized['item'][0]
        self.assertEqual(item,dict(penerima=PERSON,uraian='Sewa 1',akun_beban='6101',jumlah='100.50',tag=['operasi','kantor'],tempo_hari=30,mode_bayar='terutang',mode_pajak='tanpa_pajak'))
        self.assertTrue(normalized['tanpa_akhir']);self.assertFalse(normalized['terapkan_tertunda']);self.assertIsNone(normalized['selesai'])
        self.assertEqual(values['items'][0]['tempo_hari'],'30')

    def test_duplicate_unknown_upload_oversize_and_nonbytes_are_rejected(self):
        for candidate in (pairs()+[('csrf','again')],pairs()+[('item[1][tarif]','11')],pairs()+[('file','upload')],pairs()+[('nomor','COPY')]):
            with self.subTest(candidate=candidate[-1]),self.assertRaises(form.DokumenTidakValid):decode(candidate)
        for body in ('text',b'x'*(form.MAX_BODY+1),b'a=%FF',b'badfield'):
            with self.assertRaises(form.DokumenTidakValid):form.read_body(body)

    def test_every_fixed_financial_compat_field_is_checked_not_discarded(self):
        for key,value in form.COMPAT.items():
            data=dict(pairs());data['item[1]['+key+']']='forged'
            with self.subTest(key=key),self.assertRaises(form.DokumenTidakValid):decode(list(data.items()))
        data=dict(pairs());del data['item[1][akun_kas]']
        with self.assertRaises(form.DokumenTidakValid):decode(list(data.items()))
        values,_=decode();values['items'][0]['mode_pajak']='termasuk'
        with self.assertRaises(form.DokumenTidakValid):form.normalize(values)

    def test_bound_rows_contiguous_and_action_closed_set(self):
        self.assertEqual(len(decode(pairs(40))[0]['items']),40)
        with self.assertRaises(form.DokumenTidakValid):decode(pairs(41))
        with self.assertRaises(form.DokumenTidakValid):decode([(k.replace('item[1]','item[2]'),v)for k,v in pairs()])
        for action in('periksa','cari','tambah','salin:1','hapus:40','simpan_jadwal'):
            data=dict(pairs());data['aksi']=action;self.assertEqual(decode(list(data.items()))[1]['aksi'],action)
        for action in('posting','simpan_langsung','salin:0','hapus:100'):
            data=dict(pairs());data['aksi']=action
            with self.assertRaises(form.DokumenTidakValid):decode(list(data.items()))

    def test_period_boundaries_and_explicit_checkbox_ack(self):
        values,_=decode();values['interval_bulan']='120';values['terapkan_tertunda']='1'
        self.assertEqual(form.normalize(values)['interval_bulan'],120);self.assertTrue(form.normalize(values)['terapkan_tertunda'])
        for key,value in(('interval_bulan','0'),('interval_bulan','121'),('interval_bulan','1.0'),('mulai','1899-12-31'),('mulai','2026-02-30'),('tanpa_akhir','yes'),('terapkan_tertunda','true')):
            changed=deepcopy(values);changed[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(form.DokumenTidakValid):form.normalize(changed)
        values['tanpa_akhir']='';values['selesai']='2027-01-01';self.assertFalse(form.normalize(values)['tanpa_akhir'])
        values['selesai']='2026-12-30'
        with self.assertRaises(form.DokumenTidakValid):form.normalize(values)
        values['selesai']='2027-01-01';values['tanpa_akhir']='1'
        with self.assertRaises(form.DokumenTidakValid):form.normalize(values)

    def test_amount_precision_total_and_tempo_boundaries(self):
        values,_=decode();values['items'][0]['tempo_hari']='2147483647';values['items'][0]['jumlah']='1000000000000'
        self.assertEqual(form.normalize(values)['item'][0]['tempo_hari'],2147483647)
        for field,value in(('jumlah','0'),('jumlah','1.005'),('jumlah','1,50'),('jumlah','1e3'),('jumlah','9999999999999'),('tempo_hari','-1'),('tempo_hari','2147483648')):
            changed=deepcopy(values);changed['items'][0][field]=value
            with self.subTest(field=field,value=value),self.assertRaises(form.DokumenTidakValid):form.normalize(changed)
        values['items'].append(deepcopy(values['items'][0]))
        with self.assertRaises(form.DokumenTidakValid):form.normalize(values)

    def render(self,values=None,choices=None,revision=0,**kwargs):
        if values is None:values=decode()[0]
        return form.render_editor(SimpleNamespace(cookies={'lajur_csrf':'csrf-token'}),(PERSON,COMPANY,'hash'),ROOT,KEY,revision,values,choices,**kwargs)

    def test_disabled_scaffold_and_loaded_ids_do_not_collide(self):
        scaffold=self.render();loaded=self.render(choices={'penerima':[(PERSON,'Penerima <A>')],'akun_beban':[('6101','Sewa')]})
        self.assertIn('<fieldset class="biaya-form-fields" disabled>',scaffold)
        self.assertNotIn('<fieldset class="biaya-form-fields" disabled>',loaded)
        shellids={a['id']for t,a in Markup(scaffold).tags if 'id'in a};loadedids={a['id']for t,a in Markup(loaded).tags if 'id'in a}
        self.assertFalse(shellids&loadedids)
        self.assertIn('Penerima &lt;A&gt;',loaded)

    def test_form_contract_single_save_cancel_no_journal_or_draft_action(self):
        html=self.render(choices={},error='<bad>',preview='<p>3 tanggal server</p><details><summary>Rincian</summary></details>')
        tags=Markup(html).tags;editor=next(a for t,a in tags if t=='form')
        self.assertEqual(editor['action'],form.BASE+'/'+ROOT)
        self.assertEqual(editor['data-inline-actions'],'1');self.assertEqual(editor['data-payable-only'],'1')
        self.assertEqual(editor['data-fixed-payments'],'1')
        saves=[a for t,a in tags if t=='button'and'data-save-direct'in a]
        self.assertEqual(len(saves),1);self.assertEqual(saves[0]['value'],'simpan_jadwal')
        links=[a.get('href')for t,a in tags if t=='a']
        self.assertIn(form.BASE,links);self.assertNotIn('/jurnal-manual',links)
        self.assertNotIn('Simpan draf',html);self.assertIn('Bayar Nanti tanpa PPN',html);self.assertIn('&lt;bad&gt;',html)
        self.assertIn('3 tanggal server',html)
        self.assertIn('href="'+form.BASE+'/'+ROOT+'">Batal',self.render(choices={},revision=1))
        inputs={a['name']:a for t,a in tags if t=='input'and'name'in a}
        self.assertEqual(inputs['request_key']['value'],KEY);self.assertEqual(inputs['company']['value'],COMPANY)
        for key,value in form.COMPAT.items():self.assertEqual(inputs['item[1]['+key+']']['value'],value)

    def test_labels_reference_real_unique_controls_and_rows_keep_tempo(self):
        values,_=decode(pairs(2));html=self.render(values,choices={},focus=2)
        tags=Markup(html).tags;ids=[a['id']for t,a in tags if 'id'in a]
        self.assertEqual(len(ids),len(set(ids)))
        for t,a in tags:
            if t=='label'and'for'in a:self.assertIn(a['for'],ids)
        tempo=[a for t,a in tags if t=='input'and a.get('name','').endswith('[tempo_hari]')]
        self.assertEqual([v['value']for v in tempo],['30','30'])
        self.assertIn('value="salin:2"',html);self.assertIn('value="hapus:2"',html)
        self.assertIn('Jatuh tempo (hari dari tanggal kejadian terjadwal)',html)
        self.assertIn('bukan tanggal Sistem memproses',html)
        self.assertIn('jadwal 31 Januari + 7 hari jatuh tempo 7 Februari, meskipun diproses 10 Februari',html)
        self.assertNotIn('Jatuh tempo setelah biaya terbentuk',html)
        self.assertIn('aria-current="page"',html)
        self.assertTrue(any(t=='input'and a.get('name')=='item[2][uraian]'and'autofocus'in a for t,a in tags))

    def test_calendar_lock_is_readonly_not_disabled_and_preserves_submitted_values(self):
        html=self.render(choices={},revision=2,calendar_locked=True)
        inputs={a['name']:a for t,a in Markup(html).tags if t=='input'and'name'in a}
        for name,expected in(('mulai','2026-12-31'),('interval_bulan','1')):
            self.assertIn('readonly',inputs[name]);self.assertNotIn('disabled',inputs[name])
            self.assertEqual(inputs[name]['value'],expected)
            self.assertIn(inputs[name]['aria-describedby'],html)
        self.assertNotIn('min',inputs['mulai'])
        self.assertIn('setelah Biaya pertama terbentuk',html)

    def test_unlocked_edit_allows_calendar_without_imposing_today(self):
        html=self.render(choices={},revision=1)
        inputs={a['name']:a for t,a in Markup(html).tags if t=='input'and'name'in a}
        self.assertNotIn('readonly',inputs['mulai']);self.assertNotIn('readonly',inputs['interval_bulan'])
        self.assertNotIn('min',inputs['mulai'])

    def test_new_schedule_min_is_jakarta_today_with_date_rollover(self):
        fixed=datetime(2026,12,6,18,30,tzinfo=timezone.utc)
        with patch.object(form,'datetime')as clock:
            clock.now.side_effect=lambda zone:fixed.astimezone(zone)
            html=self.render(choices={})
        inputs={a['name']:a for t,a in Markup(html).tags if t=='input'and'name'in a}
        self.assertEqual(inputs['mulai']['min'],'2026-12-07')
        self.assertNotIn('readonly',inputs['mulai'])
        self.assertIn('diperiksa kembali saat menyimpan',html)

    def test_pending_ack_only_appears_for_edit_and_preserves_explicit_check(self):
        values,_=decode();values['terapkan_tertunda']='1'
        html=self.render(values,choices={},revision=3)
        ack=[a for t,a in Markup(html).tags if t=='input'and a.get('name')=='terapkan_tertunda']
        self.assertEqual(len(ack),1);self.assertIn('checked',ack[0])
        self.assertNotIn('name="terapkan_tertunda"',self.render(values,choices={},revision=0))

    def test_new_form_absent_ack_decodes_false_without_implicit_backlog_permission(self):
        values,context=decode([(k,v)for k,v in pairs()if k!='terapkan_tertunda'])
        self.assertEqual(values['terapkan_tertunda'],'')
        self.assertFalse(form.normalize(values)['terapkan_tertunda'])

    def test_locked_scaffold_keeps_outer_fieldset_disabled(self):
        html=self.render(revision=2,calendar_locked=True)
        self.assertIn('<fieldset class="biaya-form-fields" disabled>',html)
        self.assertEqual(sum('readonly'in a for t,a in Markup(html).tags if t=='input'),2)

    def test_live_preview_accepts_absent_ephemeral_ui_hint_and_search(self):
        data=[(k,v)for k,v in pairs()if k not in('ui_pembayaran','q')]
        values,context=form.read_body(urlencode(data).encode('ascii'),preview=True)
        self.assertEqual(context['ui_pembayaran'],'{}');self.assertEqual(context['aksi'],'periksa')
        self.assertEqual(form.normalize(values)['item'][0]['jumlah'],'100.50')
        self.assertEqual(context['request_key'],KEY)

    def test_write_and_row_refresh_still_require_ephemeral_ui_context(self):
        for action in('simpan_jadwal','tambah','cari','salin:1','hapus:1','periksa'):
            data=[(k,action if k=='aksi'else v)for k,v in pairs()if k!='ui_pembayaran']
            with self.subTest(action=action),self.assertRaises(form.DokumenTidakValid):
                form.read_body(urlencode(data).encode('ascii'))

    def test_live_preview_never_relaxes_any_identity_field(self):
        for key in('csrf','company','request_key','revisi'):
            data=[(k,v)for k,v in pairs()if k not in(key,'ui_pembayaran')]
            with self.subTest(key=key),self.assertRaises(form.DokumenTidakValid):
                form.read_body(urlencode(data).encode('ascii'),preview=True)

    def test_live_preview_cannot_save_refresh_or_omit_its_action(self):
        for action in('simpan_jadwal','cari','tambah','salin:1','hapus:1',''):
            data=[(k,action if k=='aksi'else v)for k,v in pairs()if k!='ui_pembayaran']
            with self.subTest(action=action),self.assertRaises(form.DokumenTidakValid):
                form.read_body(urlencode(data).encode('ascii'),preview=True)
        data=[(k,v)for k,v in pairs()if k not in('ui_pembayaran','aksi')]
        with self.assertRaises(form.DokumenTidakValid):form.read_body(urlencode(data).encode('ascii'),preview=True)

    def test_live_preview_keeps_duplicate_unknown_and_financial_guards(self):
        base=[(k,v)for k,v in pairs()if k!='ui_pembayaran']
        for data in(base+[('csrf','duplicate')],base+[('raw','{}')],[(k,'langsung'if k=='item[1][mode_bayar]'else v)for k,v in base]):
            with self.assertRaises(form.DokumenTidakValid):form.read_body(urlencode(data).encode('ascii'),preview=True)

if __name__=='__main__':unittest.main()
