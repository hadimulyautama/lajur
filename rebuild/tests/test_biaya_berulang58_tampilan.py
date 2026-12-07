"""Pure schedule-screen tests: precision, truthful status and safe paged output."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import biaya_berulang58_tampilan as screen
from app.list_paging import controls

NOW = datetime(2026, 12, 7, 3, 0, tzinfo=timezone.utc)
ROOT = UUID(int=5801)
DOC = UUID(int=5802)
JOURNAL = UUID(int=5803)


class Markup(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.words = []
        self.ignored = 0
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag in ('style', 'script'):
            self.ignored += 1

    def handle_endtag(self, tag):
        if tag in ('style', 'script'):
            self.ignored -= 1

    def handle_data(self, data):
        if not self.ignored:
            self.words.append(data)

    @property
    def text(self):
        return ' '.join(self.words)


class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, attrs, parent, []

    def previous(self):
        if self.parent is None:
            return None
        siblings = self.parent.children
        index = siblings.index(self)
        return siblings[index-1] if index else None

    def descendants(self, tag):
        result = []
        for child in self.children:
            if child.tag == tag:
                result.append(child)
            result.extend(child.descendants(tag))
        return result


class Structure(HTMLParser):
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self, source):
        super().__init__()
        self.root = Node('fragment', {})
        self.stack = [self.root]
        self.nodes = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.stack[-1])
        self.stack[-1].children.append(node)
        self.nodes.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack)-1, 0, -1):
            if self.stack[index].tag == tag:
                self.stack = self.stack[:index]
                break



def state(**changes):
    value = dict(jadwal=dict(akar_id=str(ROOT), id=str(UUID(int=5804)), versi=1,
                            nomor='BB-2026-1', mulai='2026-12-07', interval_bulan=1,
                            selesai='2027-12-07', referensi='Sewa gudang', aktif=True,
                            aksi='buat', waktu='2026-12-07T02:00:00+00:00',
                            item=[dict(penerima=str(UUID(int=5805)), uraian='Sewa bulanan',
                                       akun_beban='6100', jumlah='1200000.01', tag=['Gudang'], tempo_hari=7)]),
                 ordinal_berhasil=12, ordinal_berikutnya=13, tanggal_berikutnya='2027-12-07',
                 status='aktif', pelaksanaan_terakhir=None, pelaksana='Sistem perusahaan',
                 cakupan='Bayar Nanti tanpa PPN', worker=None)
    value.update(changes)
    return value


def event(ordinal=1, **changes):
    value = dict(ordinal=ordinal, tanggal='2026-12-07', jenis='berhasil', alasan='',
                 dokumen_id=str(DOC), jurnal_id=str(JOURNAL), waktu='2026-12-07T02:10:00+00:00')
    value.update(changes)
    return value


class RecurringExpenseScreenTests(unittest.TestCase):
    def setUp(self):
        self.clock = patch.object(screen, '_utc_now', return_value=NOW).start()
        self.addCleanup(patch.stopall)

    def test_scaffold_and_empty_have_different_meaning_and_real_page_navigation(self):
        shell = Markup(screen.list_panel())
        empty = Markup(screen.list_panel([]))
        self.assertIn('Memuat jadwal Biaya Berulang', shell.text)
        self.assertNotIn('Belum ada jadwal', shell.text)
        self.assertIn('Belum ada jadwal Biaya Berulang', empty.text)
        current = [attrs for tag, attrs in shell.tags if tag == 'a' and attrs.get('aria-current') == 'page']
        self.assertEqual([attrs['href'] for attrs in current], ['/biaya/berulang'])
        self.assertFalse(any(attrs.get('role') in ('tab', 'tablist') for tag, attrs in shell.tags))
        self.assertIn('Semua Biaya hasil', empty.text)
        self.assertIn('Aturan PPN ada pada setiap item', empty.text)
        self.assertIn('snapshot pada Biaya hasil', empty.text)

    def test_mobile_and_desktop_share_one_table_body_for_server_pagination(self):
        parsed = Markup(screen.list_panel([state()]))
        self.assertEqual(sum(tag == 'table' for tag, attrs in parsed.tags), 1)
        self.assertEqual(sum(tag == 'tbody' for tag, attrs in parsed.tags), 1)
        self.assertEqual(sum(tag == 'td' and 'data-label' in attrs for tag, attrs in parsed.tags), 6)
        detail_links=[attrs for tag,attrs in parsed.tags if tag=='a'and attrs.get('href')=='/biaya/berulang/'+str(ROOT)]
        self.assertEqual(len(detail_links),2)
        self.assertEqual(sum('transaction-mobile-card'in attrs.get('class','').split()for attrs in detail_links),1)
        self.assertEqual(sum(tag=='table'and'data-list-primary'in attrs for tag,attrs in parsed.tags),1)
        self.assertTrue(any(tag == 'table' and 'biaya-responsive-table' in attrs.get('class', '') for tag, attrs in parsed.tags))
        self.assertTrue(all(attrs.get('scope') == 'col' for tag, attrs in parsed.tags if tag == 'th'))

    def test_list_pager_is_adjacent_to_its_one_table_as_mobile_resolver_requires(self):
        pager = controls(screen.BASE, 1, True, dict(q='Sewa'), count=51)
        filters = '<form data-review-filter="1" method="get"><label>Cari<input name="q" value="Sewa"></label></form>'
        parsed = Structure(screen.list_panel([state()], filter_html=filters, pager_html=pager))
        footer = next(n for n in parsed.nodes if 'data-list-paging' in n.attrs)
        sibling = footer.previous()
        self.assertEqual(sibling.tag, 'div')
        self.assertIn('table-wrap', sibling.attrs.get('class', '').split())
        self.assertEqual(len(sibling.descendants('table')), 1)
        self.assertEqual(len(sibling.descendants('tbody')), 1)
        self.assertEqual(footer.parent.tag, 'section')
        search = next(n for n in parsed.nodes if 'data-review-filter' in n.attrs)
        self.assertIn('biaya-surface', search.parent.attrs.get('class', '').split())
        self.assertLess(parsed.nodes.index(search), parsed.nodes.index(sibling))

    def test_actions_stay_in_header_and_independent_history_pagers_belong_to_their_lists(self):
        event_pager = controls(screen.BASE+'/'+str(ROOT), 1, True, dict(versi_page=2), count=51, label='Pelaksanaan per halaman')
        version_pager = controls(screen.BASE+'/'+str(ROOT), 2, True, dict(page=1), count=51, label='Perubahan jadwal per halaman', page_key='versi_page')
        actions = '<a id="review-pause" href="'+screen.BASE+'/'+str(ROOT)+'/tindakan/jeda">Jeda</a>'
        versions = [dict(versi=1, aksi='buat', referensi='Sewa', waktu=NOW.isoformat())]
        parsed = Structure(screen.detail_panel(state(), [event()], versions, actions_html=actions,
                                                event_pager_html=event_pager, version_pager_html=version_pager))
        action = next(n for n in parsed.nodes if n.attrs.get('id') == 'review-pause')
        self.assertIn('biaya-toolbar', action.parent.attrs.get('class', '').split())
        footers = {n.attrs['data-list-key']: n for n in parsed.nodes if 'data-list-paging' in n.attrs}
        self.assertEqual(set(footers), {'page', 'versi_page'})
        for footer in footers.values():
            self.assertEqual(footer.previous().tag, 'ol')
        self.assertEqual(footers['page'].parent.tag, 'section')
        history = footers['versi_page'].parent.parent
        self.assertEqual(history.tag, 'details')
        self.assertIn('biaya-history', history.attrs.get('class', '').split())
        self.assertNotIn('open', history.attrs)

    def test_internal_markup_parameters_reject_non_text_values(self):
        with self.assertRaises(TypeError):
            screen.list_panel([], pager_html=None)
        with self.assertRaises(TypeError):
            screen.list_panel([], filter_html={})
        for name in ('actions_html', 'event_pager_html', 'version_pager_html'):
            with self.assertRaises(TypeError):
                screen.detail_panel(state(), **{name: []})

    def test_checkbox_style_contract_overrides_full_width_text_inputs_only_in_expense_editor(self):
        styles = screen.ui69.STYLES
        selector = '.biaya-editor input[type=checkbox]'
        self.assertIn(selector, styles)
        declarations = styles.split(selector+'{', 1)[1].split('}', 1)[0]
        for value in ('display:inline-block', 'width:20px', 'min-width:20px', 'max-width:20px', 'height:20px', 'min-height:20px', 'padding:0'):
            self.assertIn(value, declarations)
        choice = styles.split('.biaya-editor label:has(input[type=checkbox]){', 1)[1].split('}', 1)[0]
        self.assertIn('min-height:44px', choice)
        self.assertIn('display:flex', choice)

    def test_money_is_the_exact_sum_of_canonical_minor_units(self):
        value = state()
        value['jadwal']['item'] = [dict(jumlah='0.01'), dict(jumlah='0.02')]
        html = screen.list_panel([value])
        self.assertIn('Rp0,03', html)
        value['jadwal']['item'][1]['jumlah'] = '0.005'
        text = Markup(screen.list_panel([value])).text
        self.assertIn('Nilai perlu diperiksa', text)
        self.assertNotIn('Rp0,02', text)
        value['jadwal']['item'] = []
        self.assertIn('Nilai perlu diperiksa', Markup(screen.list_panel([value])).text)

    def test_pause_stop_and_finished_never_promise_a_next_execution(self):
        for status, explanation in [('dijeda', 'Jadwal dijeda'), ('dihentikan', 'Jadwal dihentikan')]:
            result = Markup(screen._next(state(status=status))).text
            self.assertIn('Tidak dijalankan', result)
            self.assertIn(explanation, result)
            self.assertNotIn('07-12-2027', result)
        self.assertIn('Jadwal selesai', Markup(screen._next(state(status='selesai'))).text)
        self.assertIn('Menunggu pemrosesan', Markup(screen._next(state(tanggal_berikutnya='2026-12-07'))).text)

    def test_active_schedule_is_not_a_worker_health_claim(self):
        html = screen.list_panel([state()])
        parsed = Markup(html)
        self.assertIn('Pelaksana otomatis belum terkonfirmasi', parsed.text)
        statuses = [attrs.get('class', '') for tag, attrs in parsed.tags if tag == 'span' and 'biaya-status' in attrs.get('class', '')]
        self.assertEqual(statuses, ['biaya-status biaya-status--info'])
        self.assertNotIn('Pelaksana otomatis terkonfirmasi.', parsed.text)

    def test_worker_freshness_requires_ready_recent_nonfuture_aware_time(self):
        ready = dict(status='siap', alasan='', diperiksa_pada=NOW.isoformat())
        self.assertIn('Pelaksana otomatis terkonfirmasi.', Markup(screen.detail_panel(state(worker=ready))).text)
        cases = [dict(ready, diperiksa_pada=(NOW-timedelta(seconds=181)).isoformat()),
                 dict(ready, diperiksa_pada=(NOW+timedelta(seconds=1)).isoformat()),
                 dict(ready, diperiksa_pada='2026-12-07T03:00:00'),
                 dict(ready, diperiksa_pada='<script>bad</script>')]
        for worker in cases:
            text = Markup(screen.detail_panel(state(worker=worker))).text
            self.assertIn('Pelaksana otomatis belum terkonfirmasi', text)
            self.assertNotIn('Pelaksana otomatis terkonfirmasi.', text)
        text = Markup(screen.detail_panel(state(worker=dict(ready, status='gangguan', alasan='transport')))).text
        self.assertIn('Koneksi pelaksana otomatis mengalami gangguan.', text)
        self.assertNotIn('Pelaksana otomatis terkonfirmasi.', text)

    def test_due_tempo_names_scheduled_date_and_never_execution_time(self):
        for tempo in (0, 7):
            value = state()
            value['jadwal']['item'][0]['tempo_hari'] = tempo
            # Late execution is a separate audit timestamp, never the due-date basis.
            value['pelaksanaan_terakhir'] = event(tanggal='2027-01-31', waktu='2027-02-10T02:00:00+00:00')
            text = Markup(screen.detail_panel(value)).text
            self.assertIn(str(tempo) + ' hari dari tanggal kejadian terjadwal', text)
            self.assertIn('bukan tanggal diproses oleh Sistem', text)
            self.assertNotIn('hari setelah biaya terbentuk', text)
        invalid = state()
        invalid['jadwal']['item'][0]['tempo_hari'] = None
        self.assertIn('Tempo perlu diperiksa', Markup(screen.detail_panel(invalid)).text)

    def test_detail_dates_and_times_are_human_dates_in_jakarta(self):
        parsed = Markup(screen.detail_panel(state(), events=[event()]))
        self.assertIn('07-12-2026', parsed.text)
        self.assertIn('07-12-2026 09:10 WIB', parsed.text)
        self.assertNotIn('2026-12-07T02:10:00', parsed.text)

    def test_links_are_only_from_valid_uuids_and_user_text_is_escaped(self):
        malicious = '"><script>alert(1)</script>'
        value = state()
        value['jadwal'].update(akar_id=malicious, nomor=malicious, referensi=malicious)
        value['jadwal']['item'][0].update(uraian=malicious, akun_beban=malicious, tag=[malicious])
        value['prinsipal_oid'] = 987654321
        value['jadwal']['pengguna_id'] = 'DO_NOT_DISPLAY_PERSON_ID'
        value['jadwal']['prinsipal'] = 'DO_NOT_DISPLAY_DATABASE_ROLE'
        value['jadwal']['prinsipal_oid'] = 987654321
        html = screen.detail_panel(value, events=[event(dokumen_id=malicious, jurnal_id='javascript:bad')])
        parsed = Markup(html)
        self.assertFalse(any(tag == 'script' for tag, attrs in parsed.tags))
        self.assertFalse(any(any(key.startswith('on') for key in attrs) for tag, attrs in parsed.tags))
        self.assertFalse(any('javascript:' in attrs.get('href', '') for tag, attrs in parsed.tags))
        self.assertNotIn('/ubah', ' '.join(attrs.get('href', '') for tag, attrs in parsed.tags))
        self.assertIn('&lt;script&gt;', html)
        for hidden in ('DO_NOT_DISPLAY_PERSON_ID', 'DO_NOT_DISPLAY_DATABASE_ROLE', '987654321'):
            self.assertNotIn(hidden, parsed.text)

    def test_details_and_history_are_read_only_and_keep_result_links(self):
        parsed = Markup(screen.detail_panel(state(), events=[event()]))
        hrefs = [attrs.get('href') for tag, attrs in parsed.tags if tag == 'a']
        self.assertIn('/biaya/berulang/'+str(ROOT)+'/ubah', hrefs)
        self.assertIn('/biaya/dokumen/'+str(DOC), hrefs)
        self.assertIn('/jurnal/'+str(JOURNAL), hrefs)
        self.assertFalse(any(tag in ('form', 'input', 'button') for tag, attrs in parsed.tags))
        stopped = Markup(screen.detail_panel(state(status='dihentikan')))
        self.assertNotIn('/biaya/berulang/'+str(ROOT)+'/ubah', [attrs.get('href') for tag, attrs in stopped.tags if tag == 'a'])

    def test_overall_counts_do_not_come_from_the_current_history_page(self):
        one_page = [event(ordinal=99, jenis='gagal', alasan='periode', dokumen_id=None, jurnal_id=None)]
        parsed = Markup(screen.detail_panel(state(counts=dict(berhasil=80, gagal=7, tertunda=3)), events=one_page))
        self.assertIn('Biaya berhasil terbentuk 80', parsed.text)
        self.assertIn('Kejadian gagal unik 7', parsed.text)
        self.assertIn('Kejadian tertunda 3', parsed.text)
        unknown = Markup(screen.detail_panel(state(), events=one_page)).text
        self.assertIn('Biaya berhasil terbentuk 12', unknown)
        self.assertIn('Kejadian gagal unik Belum tersedia', unknown)
        self.assertIn('Kejadian tertunda Belum tersedia', unknown)
        self.assertNotIn('Kejadian gagal unik 1', unknown)

    def test_history_is_not_sliced_or_reaggregated_by_presentation(self):
        events = [event(ordinal=i) for i in range(1, 32)]
        versions = [dict(versi=i, aksi='ubah', referensi='PERUBAHAN-'+str(i), waktu=NOW.isoformat()) for i in range(1, 32)]
        text = Markup(screen.detail_panel(state(), events=events, versions=versions)).text
        self.assertIn('Kejadian 31', text)
        self.assertIn('PERUBAHAN-31', text)
        self.assertEqual(text.count('Biaya terutang terbentuk.'), 31)
        version_details = [attrs for tag, attrs in Markup(screen.detail_panel(state(), versions=versions)).tags if tag == 'details']
        self.assertTrue(any('biaya-history' in x.get('class', '') and 'open' not in x for x in version_details))

    def test_reason_codes_are_meaningful_without_raw_oid_or_partial_post_claim(self):
        last = event(jenis='gagal', alasan='periode', dokumen_id=None, jurnal_id=None)
        parsed = Markup(screen.detail_panel(state(status='tertahan', pelaksanaan_terakhir=last), events=[last]))
        self.assertIn('Periode pembukuan tertutup', parsed.text)
        self.assertIn('Kejadian belum terbentuk', parsed.text)
        self.assertNotIn('Biaya terutang terbentuk.', parsed.text)
        self.assertNotIn('/biaya/dokumen/'+str(DOC), [attrs.get('href') for tag, attrs in parsed.tags if tag == 'a'])

    def test_rendering_does_not_mutate_the_supplied_state_or_history(self):
        value = state()
        events = [event()]
        before = deepcopy((value, events))
        screen.list_panel([value])
        screen.detail_panel(value, events=events)
        self.assertEqual((value, events), before)


if __name__ == '__main__':
    unittest.main()
