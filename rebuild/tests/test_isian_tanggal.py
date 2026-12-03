"""Contract of manual DMY dates and a nameless optional calendar enhancement."""
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
import sys, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import isian_tanggal as d, laba_rugi as report, laba_rugi_web as ui

class Tags(HTMLParser):
    def __init__(self,html):super().__init__();self.tags=[];self.feed(html)
    def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))

class Dates(unittest.TestCase):
    def test_strict_dmy_and_old_iso_have_identical_meaning(self):
        for human,iso in [('03-04-2026','2026-04-03'),('29-02-2024','2024-02-29'),('31-12-9999','9999-12-31')]:
            self.assertEqual(d.parse(human),date.fromisoformat(iso));self.assertEqual(d.parse(iso),d.parse(human))
        self.assertEqual(report.period({'awal':'03-04-2026','akhir':'30-04-2026'},date(2026,5,1)),report.Period(date(2026,4,3),date(2026,4,30)))

    def test_no_locale_guess_or_silent_date_normalization(self):
        for v in ['',None,True,1,'3-4-2026','03/04/2026','2026-4-03','31-04-2026','29-02-2026','00-01-2026','01-00-2026','01-01-0000','01-01-10000',' 03-04-2026','03-04-2026 ','２０２６-04-03']:
            with self.subTest(value=v),self.assertRaises(ValueError):d.parse(v)
        for values in [{'awal':'30-04-2026','akhir':'03-04-2026'},{'awal':'29-02-2026','akhir':'01-03-2026'}]:
            with self.subTest(values=values),self.assertRaises(report.InvalidRange):report.period(values,date(2026,4,1))

    def test_only_visible_fields_are_successful_form_controls(self):
        html=d.field('awal','Tanggal awal','2026-04-03',prefix='lr',help_id='lr-date-help')
        inputs=[a for t,a in Tags(html).tags if t=='input'];self.assertEqual(len(inputs),2)
        human,native=inputs;self.assertEqual((human['name'],human['value'],human['type']),('awal','03-04-2026','text'))
        self.assertIn('required',human);self.assertEqual(human['pattern'],'[0-9]{2}-[0-9]{2}-[0-9]{4}')
        self.assertEqual((native['value'],native['type'],native['tabindex'],native['aria-hidden']),('2026-04-03','date','-1','true'))
        self.assertNotIn('name',native);self.assertNotIn('required',native)
        button=next(a for t,a in Tags(html).tags if t=='button');self.assertEqual(button['type'],'button');self.assertIn('hidden',button);self.assertEqual(button['aria-label'],'Pilih tanggal awal')

    def test_escaped_invalid_input_and_error_remain_editable(self):
        html=d.field('akhir','Tanggal <akhir>','"><script>alert(1)</script>',prefix='lr',help_id='lr-date-help',error='<error>',autofocus=True)
        self.assertNotIn('<script>',html);self.assertIn('&lt;error&gt;',html)
        human=next(a for t,a in Tags(html).tags if t=='input');self.assertEqual(human['aria-invalid'],'true');self.assertIn('lr-akhir-error',human['aria-describedby']);self.assertIn('autofocus',human)
        self.assertIn('value=""',html)
        with self.assertRaises(ValueError):d.field('bad"name','Date','',prefix='lr',help_id='lr-date-help')

    def test_form_error_still_renders_old_iso_dates_as_dmy(self):
        html=ui.filters({'awal':'2026-04-03','akhir':'2026-04-30'},('actor','company','csrf'),{'form':'Perusahaan berubah.'})
        tags=Tags(html).tags;values={a['name']:a.get('value') for t,a in tags if t=='input' and 'name' in a}
        self.assertEqual(values['awal'],'03-04-2026');self.assertEqual(values['akhir'],'30-04-2026')
        self.assertIn('Format DD-MM-YYYY',html);self.assertIn(d.SCRIPT,html)

    def test_picker_is_progressive_and_does_not_submit(self):
        self.assertIn("typeof picker.showPicker!=='function'",d.SCRIPT);self.assertIn('catch{button.hidden=true;text.focus();}',d.SCRIPT)
        self.assertNotIn('.submit(',d.SCRIPT);self.assertNotIn('requestSubmit',d.SCRIPT);self.assertNotIn('Date.parse',d.SCRIPT)
        self.assertIn('font-size:16px',d.STYLE);self.assertIn('min-height:44px',d.STYLE)

if __name__=='__main__':unittest.main()
