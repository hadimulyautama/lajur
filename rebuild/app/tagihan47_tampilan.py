"""Goods-invoice editor using shared commercial controls and explicit impacts."""
import re
from . import penjualan_kontrak47 as domain, isian_tanggal
from .komersial_tampilan import STYLE as COMMERCIAL_STYLE, hidden, field, select, textarea, picker, money, _meta
from .produk_web import text, table
from .persediaan_forms import json_data
from .tampilan_tanggal import tanggal_tampil
from .penjualan_navigasi import PLUS
from .tagihan47_client import SCRIPT

BASE = domain.BASE
STYLE = COMMERCIAL_STYLE + '''<style>
.invoice47-ui{min-width:0}.invoice47-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(280px,340px);gap:24px;align-items:start}.invoice47-main{min-width:0}.invoice47-ui .invoice47-summary{margin-top:0;position:sticky;top:20px}.invoice47-ui .invoice47-fixed{min-height:44px;padding:10px 12px;border:1px solid var(--line);border-radius:9px;background:var(--soft);overflow-wrap:anywhere}.invoice47-ui .invoice47-fixed-label{display:block;font-weight:650;margin-bottom:6px}.invoice47-ui .invoice47-source{border-left:3px solid var(--line);padding:4px 14px;margin:0 0 20px;overflow-wrap:anywhere}.invoice47-ui .invoice47-source p{margin:6px 0}.invoice47-ui .invoice47-mode{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:5px 10px;margin-bottom:20px;font-size:14px;font-weight:650;background:var(--soft)}.invoice47-ui .invoice47-summary .quote-meta{grid-template-columns:1fr;gap:12px;margin:16px 0}.invoice47-ui .invoice47-summary .quote-meta>div{display:flex;justify-content:space-between;gap:14px;align-items:baseline}.invoice47-ui .invoice47-summary .quote-meta dd{margin:0;text-align:right;font-variant-numeric:tabular-nums}.invoice47-ui .invoice47-summary .quote-actions{align-items:stretch;flex-direction:column}.invoice47-ui .invoice47-summary .quote-actions a{justify-content:center}.invoice47-ui .invoice47-summary .quote-total{font-size:22px}.invoice47-ui .invoice47-journal{overflow-x:auto;max-width:100%}.invoice47-ui .invoice47-journal table{min-width:440px}.invoice47-ui .invoice47-journal td:nth-child(n+2){white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}.invoice47-ui .invoice47-dp{border-top:1px solid var(--line);margin-top:24px;padding-top:14px}.invoice47-ui .invoice47-dp-row{border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0}.invoice47-ui .invoice47-source-note{font-size:14px;color:var(--muted)}.invoice47-ui .quote-actions button{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px}.invoice47-ui .invoice47-summary details{margin-top:16px}.invoice47-ui [hidden]{display:none!important}
@media(max-width:1100px){.invoice47-grid{grid-template-columns:minmax(0,1fr)}.invoice47-ui .invoice47-summary{position:static}.invoice47-ui .invoice47-summary .quote-meta{grid-template-columns:repeat(2,minmax(0,1fr))}.invoice47-ui .invoice47-summary .quote-meta>div{display:block}.invoice47-ui .invoice47-summary .quote-meta dd{text-align:left;margin-top:4px}}
@media(max-width:760px){.invoice47-ui .invoice47-summary .quote-meta{grid-template-columns:1fr}.invoice47-ui .quote-actions [data-invoice-save]{width:100%}.invoice47-ui .invoice47-summary .quote-meta>div{display:flex}.invoice47-ui .invoice47-summary .quote-meta dd{text-align:right}.invoice47-ui .invoice47-source{padding-inline:10px}}
</style>'''


def _options(options, kind):
    value = (options or {}).get(kind) or []
    return value if isinstance(value, dict) else dict(items=value, more=False)


def _label(options, kind, value):
    return next((row['label'] for row in _options(options, kind).get('items', [])
                 if str(row['value']) == str(value)), str(value or 'Belum dipilih'))


def _fixed(name, label, value, display):
    return ('<div>'+hidden(name, value)+'<span class="invoice47-fixed-label">'+text(label)
            +'</span><div class="invoice47-fixed">'+text(display)+'</div></div>')


def _minor(value):
    return 'Belum dihitung' if value is None else money(value)


def _source_info(options):
    source = (options or {}).get('sumber')
    if not isinstance(source, dict):
        return '<p class="invoice47-source-note">Produk, versi, satuan dan akun pendapatan mengikuti Pengiriman sumber. Jumlah yang ditagih dapat disesuaikan sampai sisa yang tersedia.</p>'
    body = '<div class="invoice47-source">'
    if source.get('pesanan_nomor'):
        body += '<p><strong>Pemesanan '+text(source['pesanan_nomor'])+'</strong></p>'
    if source.get('nomor'):
        body += '<p>Pengiriman '+text(source['nomor'])+'</p>'
    if source.get('pelanggan_label'):
        body += '<p>'+text(source['pelanggan_label'])+'</p>'
    body += '<p class="quote-note">Tagihan memakai penyerahan ini. Stok, HPP dan pendapatan asal tidak dicatat ulang.</p></div>'
    return body


def _units(options, row):
    chosen = next((value for value in _options(options, 'produk').get('items', [])
                   if str(value['value']) == str(row.get('produk', ''))), {})
    data = chosen.get('data') or {}
    units = [(str(unit.get('value', unit.get('code', ''))),
              unit.get('label', unit.get('value', unit.get('code', ''))))
             for unit in data.get('satuan', [])]
    current = row.get('satuan', '')
    if current and not any(code == current for code, _ in units):
        units.insert(0, (current, current))
    return [('', 'Pilih satuan'), *units]


def _item(row, index, raw, options):
    prefix = 'item.'+str(index)+'.'; linked = raw.get('mode') == 'dari_pengiriman'
    account = next((entry['akun'] for entry in raw.get('akun_pendapatan', [])
                    if entry.get('item') == row.get('id')), '')
    source = next((entry['pengiriman'] for entry in raw.get('sumber', [])
                   if entry.get('item') == row.get('id')), '')
    body = '<fieldset class="quote-item" data-invoice-row><legend>Produk '+str(index+1)+'</legend>'
    body += hidden(prefix+'id', row.get('id', ''))+hidden(prefix+'produk_revisi', row.get('produk_revisi', ''))+hidden(prefix+'pengiriman', source)
    body += '<div class="quote-item-grid">'
    if linked:
        body += '<div class="quote-span2">'+_fixed(prefix+'produk', 'Produk dari Pengiriman', row.get('produk', ''), _label(options, 'produk', row.get('produk', '')))+'</div>'
        body += _fixed(prefix+'satuan', 'Satuan sumber', row.get('satuan', ''), row.get('satuan', ''))
    else:
        body += '<div class="quote-span2">'+picker(prefix+'produk', 'Produk', 'produk', _options(options, 'produk'), row.get('produk', ''))+'</div>'
        body += select(prefix+'satuan', 'Satuan', _units(options, row), row.get('satuan', ''), 'required')
    body += '<div class="quote-wide">'+textarea(prefix+'deskripsi', 'Deskripsi (opsional)', row.get('deskripsi', ''), 1000)+'</div>'
    body += field(prefix+'jumlah', 'Jumlah ditagih' if linked else 'Jumlah', row.get('jumlah', ''), 'required inputmode="decimal" maxlength="24" pattern="[0-9]+([.][0-9]{1,6})?"')
    body += field(prefix+'harga', 'Harga per satuan (Rp)', row.get('harga', ''), 'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
    body += select(prefix+'diskon_jenis', 'Jenis diskon', [('persen', 'Persen (%)'), ('nominal', 'Nominal per baris (Rp)')], row.get('diskon_jenis', 'persen'))
    body += field(prefix+'diskon', 'Diskon', row.get('diskon', '0'), 'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
    if linked:
        body += _fixed(prefix+'versi_ppn', 'PPN sumber', row.get('versi_ppn', ''), _label(options, 'ppn', row.get('versi_ppn', '')) if row.get('versi_ppn') else 'Tanpa PPN')
        body += _fixed(prefix+'akun_pendapatan', 'Akun pendapatan sumber', account, _label(options, 'pendapatan', account))
    else:
        body += picker(prefix+'versi_ppn', 'PPN', 'ppn', _options(options, 'ppn'), row.get('versi_ppn', ''), required=False)
        body += picker(prefix+'akun_pendapatan', 'Akun pendapatan', 'pendapatan', _options(options, 'pendapatan'), account)
    body += '</div><div class="quote-actions"><button type="button" class="secondary" data-invoice-remove>Hapus baris '+str(index+1)+'</button></div></fieldset>'
    return body


def _dp_row(row, index, raw, options):
    prefix = 'dp.'+str(index)+'.'
    item_options = [(str(item.get('id', '')), 'Produk '+str(number+1)+' · '+str(item.get('deskripsi') or _label(options, 'produk', item.get('produk', ''))))
                    for number, item in enumerate(raw.get('item', []))]
    chosen = next((entry for entry in _options(options, 'dp').get('items', []) if str(entry['value']) == str(row.get('sumber', ''))), {})
    available = (chosen.get('data') or {}).get('tersedia_minor')
    return ('<fieldset class="invoice47-dp-row" data-invoice-dp-row><legend>Alokasi DP '+str(index+1)+'</legend>'
            +hidden(prefix+'versi', row.get('versi', ''))+'<div class="quote-fields">'
            +picker(prefix+'sumber', 'Uang muka sumber', 'dp', _options(options, 'dp'), row.get('sumber', ''))
            +select(prefix+'item', 'Digunakan untuk item', [('', 'Pilih item tagihan'), *item_options], row.get('item', ''), 'required')
            +field(prefix+'jumlah', 'DP digunakan (Rp)', row.get('jumlah', ''), 'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
            +'</div><p class="quote-note" data-invoice-dp-available>Tersedia dari DP ini: '+_minor(available)+'.</p><div class="quote-actions"><button type="button" class="secondary" data-invoice-dp-remove>Hapus alokasi</button></div></fieldset>')


def impact(snapshot=None):
    if not snapshot:
        return '<h3>Dampak sebelum simpan</h3><p class="quote-note">Lengkapi pelanggan, tanggal dan rincian produk untuk melihat tagihan, DP dan jurnal.</p>'
    mode = (snapshot.get('isian') or {}).get('mode', snapshot.get('mode'))
    pairs = [('Nilai sebelum PPN', _minor(snapshot.get('neto_minor'))), ('PPN', _minor(snapshot.get('ppn_minor')))]
    dp = snapshot.get('alokasi_dp_minor', snapshot.get('total_dp_minor'))
    pairs += [('DP diperhitungkan', _minor(dp)), ('Sisa piutang', _minor(snapshot.get('sisa_piutang_minor')))]
    previous = snapshot.get('sebelum') if isinstance(snapshot.get('sebelum'), dict) else None
    body = ''
    if previous is not None:
        body += '<h3>Sebelum perubahan</h3>'+_meta([('Total tagihan asal', _minor(previous.get('total_minor'))), ('Sisa piutang asal', _minor(previous.get('sisa_minor'))), ('Kredit pelanggan asal', _minor(previous.get('kredit_minor')))])
    body += '<h3>'+('Setelah perubahan disimpan' if previous is not None else 'Dampak setelah disimpan')+'</h3><p class="quote-total">'+_minor(snapshot.get('total_minor'))+'</p>'+_meta(pairs)
    if previous is not None and snapshot.get('fisik_tindakan') is False:
        body += '<p class="quote-note">Perubahan ini tidak menggerakkan stok atau menghitung ulang HPP. Jurnal asal tetap dan koreksi dicatat berjejak.</p>'
    elif previous is not None and snapshot.get('fisik_tindakan') is True:
        body += '<p class="quote-note">Koreksi fisik membalik efek asal lalu mencatat pengganti secara atomik. Jurnal dan sumber biaya asal tetap dapat ditelusuri.</p>'
    elif mode == 'dari_pengiriman':
        body += '<p class="quote-note">Stok, HPP dan pendapatan sumber tidak dicatat ulang. Perubahan kesepakatan harga, bila ada, ditunjukkan pada jurnal penyesuaian.</p>'
    else:
        body += '<p class="quote-note">Stok keluar dan pendapatan dicatat sekali pada tagihan mandiri ini. HPP: '+_minor(snapshot.get('total_hpp_minor'))+'.</p>'
    legs = snapshot.get('expected_jurnal') or {}
    if isinstance(legs, dict) and any(isinstance(lines, list) and lines for lines in legs.values()):
        body += '<details><summary>Rincian jurnal</summary>'
        for key, lines in legs.items():
            if not isinstance(lines, list) or not lines:
                continue
            rows = ''.join('<tr><td>'+text(line.get('akun', ''))+' · '+text(line.get('nama', ''))+'</td><td>'+_minor(line.get('debit'))+'</td><td>'+_minor(line.get('kredit'))+'</td></tr>' for line in lines)
            title = 'Pembalik jurnal asal '+key.removeprefix('balik_').lstrip('0') if key.startswith('balik_') else {'harga': 'Penyesuaian harga', 'catat': 'Pencatatan tagihan', 'alokasi_dp': 'Perhitungan DP'}.get(key, key)
            body += '<div class="invoice47-journal">'+table(title, ('Akun', 'Debit', 'Kredit'), rows)+'</div>'
        body += '</details>'
    return body


def editor(ident, values, options=None, snapshot=None, error='', loading=False, writable=False, uncertain=False):
    options = options or {}; raw = values.get('raw') or {}; linked = raw.get('mode') == 'dari_pengiriman'
    mode_aksi = values.get('mode_aksi', 'buat')
    editing = mode_aksi == 'ubah'; cancel = BASE+'/'+str(ident) if editing else BASE
    title = 'Ubah Faktur Barang' if editing else 'Tambah Faktur Barang'
    if loading:
        labels = ('Pelanggan', 'Tanggal tagihan', 'Jatuh tempo', 'Referensi', 'Produk', 'Jumlah', 'Harga per satuan')
        skeleton = '<section class="panel" data-invoice-skeleton aria-busy="true"><h2>'+title+'</h2><fieldset disabled><div class="quote-fields">'+''.join('<label>'+label+'<input aria-label="'+label+'" placeholder="Memuat…"></label>' for label in labels)+'</div><section class="quote-impact">'+impact()+'</section><button type="button" disabled>Simpan Faktur Barang</button></fieldset><p><a href="'+text(cancel)+'">Batal</a></p></section>'
        return STYLE+'<div class="quote-ui invoice47-ui">'+skeleton+'</div>'
    error_data = error if isinstance(error, dict) else dict(message=error)
    alert = ('<div class="quote-alert" id="invoice47-error" role="alert" tabindex="-1" data-invoice-error-field="'+text(error_data.get('field', ''))+'" data-invoice-error-clearable="'+('1' if error_data.get('preview_clearable') is True else '0')+'">'+text(error_data.get('message', ''))+'</div>') if error_data.get('message') else ''
    transport = ''.join(hidden(key, values.get(key, '')) for key in ('csrf', 'company', 'permintaan', 'revisi', 'fingerprint'))+hidden('aksi', 'simpan')+hidden('mode_aksi', mode_aksi)+hidden('mode', raw.get('mode', 'langsung'))
    mode_label = 'Dari Pengiriman' if linked else 'Mandiri · penyerahan dan tagihan pada tanggal yang sama'
    fields = hidden('harga_termasuk_pajak', '1' if raw.get('harga_termasuk_pajak') else '0') if linked else ''
    fields += _fixed('pelanggan', 'Pelanggan sumber', raw.get('pelanggan', ''), _label(options, 'pelanggan', raw.get('pelanggan', ''))) if linked else picker('pelanggan', 'Pelanggan', 'pelanggan', _options(options, 'pelanggan'), raw.get('pelanggan', ''))
    fields += isian_tanggal.field('tanggal', 'Tanggal tagihan', raw.get('tanggal', ''), prefix='invoice47', help_id='invoice47-date-help')
    fields += isian_tanggal.field('jatuh_tempo', 'Jatuh tempo', raw.get('jatuh_tempo', ''), prefix='invoice47', help_id='invoice47-date-help')
    fields += field('termin', 'Termin (opsional)', raw.get('termin', ''), 'maxlength="80"')+field('referensi', 'Referensi (opsional)', raw.get('referensi', ''), 'maxlength="160"')
    fields += picker('akun_piutang', 'Akun piutang tagihan', 'piutang', _options(options, 'piutang'), raw.get('akun_piutang', ''))
    fields += _fixed('gudang', 'Gudang asal', '', 'Mengikuti setiap Pengiriman sumber') if linked else picker('gudang', 'Gudang asal', 'gudang', _options(options, 'gudang'), raw.get('gudang', ''))
    if not linked:
        fields += '<label class="quote-check"><input type="checkbox" name="harga_termasuk_pajak" value="1"'+(' checked' if raw.get('harga_termasuk_pajak') else '')+'>Harga termasuk PPN</label>'
    else:
        fields += '<p class="quote-note">Harga sumber '+('termasuk PPN.' if raw.get('harga_termasuk_pajak') else 'belum termasuk PPN.')+'</p>'
    controls = '<div class="invoice47-mode">'+mode_label+'</div>'+(_source_info(options) if linked else '')+'<div class="quote-fields">'+fields+'</div><p class="quote-note" id="invoice47-date-help">Format DD-MM-YYYY. Jatuh tempo tidak boleh mendahului tanggal tagihan.</p>'
    controls += ('<div class="quote-wide">'+textarea('alasan_koreksi', 'Alasan perubahan', values.get('alasan_koreksi', ''), 1000).replace('<textarea ', '<textarea required ')+ '</div><p class="quote-note">Perubahan dicatat sebagai versi baru dengan jejak jurnal asal, bukan menimpa transaksi sebelumnya.</p>') if editing else hidden('alasan_koreksi', '')
    controls += hidden('tanggal_pajak', raw.get('tanggal_pajak', ''))+hidden('kejadian_pajak', raw.get('kejadian_pajak', ''))
    controls += '<h3>Rincian produk</h3><p class="quote-note">Jumlah maksimal enam desimal; harga dan diskon maksimal dua desimal. Gunakan titik untuk desimal, tanpa pemisah ribuan.</p><div data-invoice-rows>'+''.join(_item(row, index, raw, options) for index, row in enumerate(raw.get('item', [])))+'</div>'
    if not linked:
        controls += '<button type="button" class="secondary" data-invoice-add>'+PLUS+'Tambah produk</button>'
    controls += textarea('alasan_penyesuaian', 'Alasan perubahan kesepakatan harga (bila harga sumber diubah)' if linked else 'Catatan penyesuaian sumber', raw.get('alasan_penyesuaian', ''), 1000) if linked else hidden('alasan_penyesuaian', '')
    controls += '<section class="invoice47-dp"><h3>Perhitungkan uang muka</h3><p class="quote-note">DP yang sudah diterima digunakan untuk mengurangi piutang. Ini tidak menerima uang baru. Usulan per item dapat ditinjau dan disesuaikan.</p><div data-invoice-dp-rows>'+''.join(_dp_row(row, index, raw, options) for index, row in enumerate(raw.get('alokasi_dp', [])))+'</div>'
    if _options(options, 'dp').get('items') or raw.get('alokasi_dp'):
        controls += '<button type="button" class="secondary" data-invoice-dp-add>'+PLUS+'Gunakan DP</button>'
    else:
        controls += '<p class="quote-note">Tidak ada DP tersedia untuk sumber ini.</p>'
    controls += '</section>'+textarea('pesan', 'Pesan (opsional)', raw.get('pesan', ''), 2000)
    recovery = ('<div class="quote-submitted" role="status"><h3>Periksa hasil penyimpanan</h3><p>Hasil belum pasti. Isian dan identitas permintaan tetap dipertahankan. Periksa hasil sebelum mencoba lagi.</p><a href="'+BASE+'/status/'+text(values.get('permintaan', ''))+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a></div>') if uncertain else ''
    valid_fp = bool(re.fullmatch('[0-9a-f]{64}', str(values.get('fingerprint', '')))) and snapshot is not None
    summary = '<aside class="quote-impact invoice47-summary"><div data-invoice-impact aria-live="polite">'+impact(snapshot)+'</div><div class="quote-actions"><button type="submit" data-invoice-save'+(' disabled' if not valid_fp or not writable or uncertain else '')+'>Simpan Faktur Barang</button><a href="'+text(cancel)+'" data-invoice-cancel>Batal</a><span data-invoice-state role="status"></span></div></aside>'
    templates = '<template data-invoice-dp-template>'+_dp_row({}, 0, raw, options)+'</template>'
    body = '<section class="panel"><h2>'+title+'</h2>'+alert+'<form method="post" action="'+BASE+'/simpan/'+text(ident)+'" data-invoice-editor data-company="'+text(values.get('company', ''))+'" data-writable="'+('1' if writable else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'">'+transport+recovery+'<fieldset'+(' disabled' if not writable or uncertain else '')+'><div class="invoice47-grid"><div class="invoice47-main">'+controls+'</div>'+summary+'</div></fieldset>'+templates+'</form></section>'
    return STYLE+isian_tanggal.STYLE+'<div class="quote-ui invoice47-ui">'+body+'</div>'+isian_tanggal.SCRIPT+SCRIPT
