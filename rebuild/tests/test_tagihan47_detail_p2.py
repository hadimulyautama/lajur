"""Presentation-only regression for actual QA P2; no database or browser."""
from pathlib import Path
import sys,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import tagihan47_detail as invoice,tagihan47_aksi_web as settlement

ROOT='10000000-0000-0000-0000-000000000001'
ACTOR='356b5902-cb5b-4df3-8b09-c75ed62d07c0'

class PresentationP2(unittest.TestCase):
    def render_settlement(self,**overrides):
        row=dict(id=ROOT,nomor='RPB-1',aksi='buat',tanggal='2026-12-06',waktu='2026-12-06T18:15:07.467173+00:00',pengguna_id=ACTOR,isian=dict(referensi='<safe>'),snapshot={},can_edit=True,can_delete=True)
        row.update(overrides)
        version=dict(revisi=1,aksi='buat',tanggal='2026-12-06',pengguna_id=ACTOR,waktu=row['waktu'])
        with patch.object(settlement.view,'return_impact',return_value='<p>Dampak</p>'):
            return settlement._detail_html(dict(kind='retur',context=dict(tagihan=ROOT),record=dict(pelanggan_label='Pelanggan <A>')),row,[version],[],'','')

    def test_iso_offset_and_z_show_wib_with_day_rollover(self):
        for value in ('2026-12-06T18:15:07+00:00','2026-12-06T18:15:07Z','2026-12-07T01:15:07+07:00'):
            self.assertEqual(invoice._timestamp(value),'07-12-2026 01:15 WIB')
        self.assertEqual(invoice._timestamp('2026-12-06'),'06-12-2026')
        self.assertNotIn('WIB',invoice._timestamp('2026-12-06T18:15:00'))

    def test_settlement_header_and_history_share_timestamp_and_explicit_id(self):
        html=self.render_settlement()
        self.assertEqual(html.count('07-12-2026 01:15 WIB'),2)
        self.assertNotIn('2026-12-06T18:',html)
        self.assertIn('title="ID pengguna: '+ACTOR+'"',html)
        self.assertIn('ID pengguna 356b5902…d62d07c0',html)
        self.assertIn('&lt;safe&gt;',html);self.assertIn('Pelanggan &lt;A&gt;',html)
        self.assertIn('</span><small>07-12-2026 01:15 WIB</small>',html)

    def test_settlement_actions_keep_routes_separate_and_44px_targets(self):
        html=self.render_settlement()
        self.assertIn('class="settlement47-actions" aria-label="Aksi transaksi"',html)
        self.assertIn('href="/penjualan/barang/retur/'+ROOT+'/ubah">Ubah</a>',html)
        self.assertIn('href="/penjualan/barang/retur/'+ROOT+'/hapus">Hapus</a>',html)
        self.assertIn('gap:8px 16px',html);self.assertIn('min-height:44px;padding:0 12px',html)
        self.assertIn('a:focus-visible',html)
        blocked=self.render_settlement(can_delete=False,delete_blocked_reason='Masih terpakai')
        self.assertNotIn('/'+ROOT+'/hapus"',blocked);self.assertIn('Masih terpakai',blocked)
        self.assertNotIn('aria-label="Aksi transaksi"',self.render_settlement(historical=True))

    def test_actor_fallback_preserves_real_names_and_escapes_unresolved_input(self):
        self.assertEqual(invoice._actor('Nama sah <A>'),'Nama sah &lt;A&gt;')
        self.assertEqual(invoice._actor(None),'Pelaku belum tersedia')
        self.assertNotIn('<script>',invoice._actor('<script>x</script>'))
        html=self.render_settlement(pengguna_label='Nama sah <A>')
        self.assertIn('Nama sah &lt;A&gt;',html)
        self.assertNotIn('<dd>ID pengguna',html)

    def test_invoice_history_notes_are_block_separated_and_actions_remain_explicit(self):
        row=dict(history=[dict(jenis='penerimaan',tanggal='2026-12-06',waktu='2026-12-06T18:15:00Z',revisi=2,aksi='ubah',efektif=True,jumlah_minor=3000,can_edit=True,can_delete=True,actions=dict(edit='/penjualan/barang/penerimaan/'+ROOT+'/ubah',delete='/penjualan/barang/penerimaan/'+ROOT+'/hapus'))])
        html=invoice.STYLE+invoice._history(row)
        self.assertIn('.invoice47-history small{display:block;margin-top:4px',html)
        self.assertIn('06-12-2026<small>Dicatat 07-12-2026 01:15 WIB</small>',html)
        self.assertIn('Rp 30,00<small>Nilai versi efektif.</small>',html)
        self.assertIn('Versi 2<small>Aktif</small><small>Dikoreksi</small>',html)
        self.assertIn('class="invoice47-history-actions"',html)
        self.assertIn('Nilai antarversi tidak dijumlahkan sebagai kas masuk baru.',html)

if __name__=='__main__':unittest.main()
