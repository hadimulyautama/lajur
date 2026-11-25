"""Read-only, tenant-scoped expense review; posting revalidates inside PostgreSQL."""
from .tampilan_tanggal import tanggal_tampil
from fractions import Fraction
from html import escape
from uuid import UUID

from .dokumen_biaya import DokumenTidakValid, PPNPembelian, ReferensiBiaya, pratinjau
from .kas_bank import KELOMPOK, rupiah


def hitung(conn, values):
    """Resolve trusted catalogues from one read snapshot, never from browser labels."""
    for number, row in enumerate(values['items'], 1):
        if row.get('mode_pajak', 'tanpa_pajak') != 'tanpa_pajak' and row.get('kredit_ppn') not in ('beban','masukan'):
            raise DokumenTidakValid(f'Item {number}: pilih PPN Masukan atau bagian dari biaya.')
    contacts = conn.execute("""SELECT id,nama,tipe,coalesce(nullif(detail->>'akun_utang',''),'2100')
        FROM lajur.kontak WHERE aktif AND id=ANY(%s::uuid[])""",
        ([UUID(row['penerima']) for row in values['items'] if row.get('penerima')],)).fetchall()
    accounts = conn.execute(KELOMPOK + """
        SELECT r.kode,r.nama,r.kategori,r.saldo_normal,r.kode IN (SELECT kode FROM kas)
        FROM lajur.rekening r WHERE r.aktif AND NOT EXISTS(
            SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=r.perusahaan_id
              AND ch.induk_kode=r.kode AND ch.aktif)
    """).fetchall()
    tax_ids = [UUID(row['versi_pajak']) for row in values['items'] if row.get('versi_pajak')]
    taxes = conn.execute("""SELECT v.id,p.kode,p.nama,v.mulai,
          coalesce(v.sampai,(SELECT min(n.mulai)-1 FROM lajur.versi_pajak n
              WHERE (n.perusahaan_id,n.pajak_id)=(v.perusahaan_id,v.pajak_id) AND n.mulai>v.mulai)),
          v.tarif,v.akun
        FROM lajur.versi_pajak v JOIN lajur.pajak p ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
        WHERE p.aktif AND p.arah='beli' AND v.perlakuan IN ('terutang','nol') AND v.metode='umum'
          AND v.id=ANY(%s::uuid[])""", (tax_ids,)).fetchall()
    ref = ReferensiBiaya(
        {ident: account if 'pemasok' in kinds else None for ident,_,kinds,account in contacts},
        frozenset(code for code,_,kind,normal,_ in accounts if kind=='beban' and normal=='debit'),
        frozenset(code for code,_,kind,normal,cash in accounts if kind=='aset' and normal=='debit' and cash and code!='1100'),
        frozenset(code for code,_,kind,normal,_ in accounts if kind=='liabilitas' and normal=='kredit'),
        frozenset(code for code,_,kind,_,_ in accounts if kind=='aset'),
        {ident: PPNPembelian(start,end,Fraction(rate)/100,account,False)
         for ident,_,_,start,end,rate,account in taxes},
    )
    labels = {str(ident): name for ident,name,_,_ in contacts}
    labels.update({code: code+' · '+name for code,name,_,_,_ in accounts})
    labels.update({str(ident): code+' · '+name+' · '+tanggal_tampil(start)
                   for ident,code,name,start,_,_,_ in taxes})
    raw = dict(values, nomor=values.get('nomor') or 'Otomatis saat simpan')
    return pratinjau(raw, ref), labels


def _text(value):
    return escape(str(value), quote=True)


def ringkasan(preview, labels, *, saved=False, correction=False, immediate_correction=False):
    def label(value):
        return _text(labels.get(str(value),value))
    rows = []
    input_tax = 0
    for number,item in enumerate(preview.items,1):
        recovered = bool(item.snapshot_ppn and item.snapshot_ppn.dapat_dikreditkan)
        if recovered:
            input_tax += item.ppn
        expense = item.nilai_sebelum_pajak if recovered else item.total
        payment = (('Rekening kas pengganti: ' if correction else 'Dibayar langsung dari ') if item.mode_bayar=='langsung' else ('Akun utang: ' if correction else 'Utang baru pada '))+label(item.akun_lawan)
        due = f' · Jatuh tempo {tanggal_tampil(item.jatuh_tempo)}' if item.jatuh_tempo else ''
        tax = ('Tanpa PPN' if item.snapshot_ppn is None else
               label(item.versi_pajak)+' · '+('PPN Masukan' if recovered else 'PPN menjadi biaya'))
        rows.append(f'<li class="review-item"><h3>Item {number} · {label(item.penerima)}</h3>'
            f'<p>{_text(item.uraian)}</p><dl><div><dt>Akun beban</dt><dd>{label(item.akun_beban)}</dd></div>'
            f'<div><dt>Beban di jurnal</dt><dd>{rupiah(expense)}</dd></div>'
            f'<div><dt>Nilai sebelum PPN</dt><dd>{rupiah(item.nilai_sebelum_pajak)}</dd></div>'
            f'<div><dt>PPN</dt><dd>{rupiah(item.ppn)}</dd></div>'
            f'<div><dt>Total item</dt><dd>{rupiah(item.total)}</dd></div>'
            f'<div><dt>Tag</dt><dd>{_text(", ".join(item.tag) or "—")}</dd></div></dl>'
            f'<p>{payment}{due}</p><p class="muted">{tax}</p></li>')
    journal = ''.join(f'<tr><th scope="row">{label(row.akun)}</th><td>{rupiah(row.debit)}</td>'
                      f'<td>{rupiah(row.kredit)}</td></tr>' for row in preview.jurnal)
    cards = ''.join(f'<div><dt>{title}</dt><dd>{rupiah(value)}</dd></div>' for title,value in (
        ('Total bruto',preview.total),('Kas pada jurnal pengganti' if correction else 'Dibayar langsung',preview.dibayar),('Utang bruto pengganti' if correction else 'Utang baru',preview.terutang),
        ('PPN seluruh item',sum(item.ppn for item in preview.items))))
    state = 'Usulan pengganti · belum disimpan' if correction else 'Versi draf tersimpan' if saved else 'Perkiraan biaya · belum disimpan'
    posting_note=('Koreksi membalik jurnal asal dan mencatat pengganti. Pembayaran tetap pada item asal; utang bruto di bawah belum dikurangi pembayaran tercatat. Lihat perbandingan sisa utang sebelum Simpan. ' if correction else 'Memposting mencatat beban, saldo buku rekening, dan utang di atas. Tidak memindahkan uang di bank. ')
    if immediate_correction:posting_note='Koreksi mengganti catatan biaya dan saldo buku rekening pada tanggal asal. Tidak menjalankan pembayaran atau transfer bank. '
    marker = '' if saved else ' data-review-unsaved'
    return (STYLES+'<section class="panel expense-review"'+marker+' aria-labelledby="review-heading">'
        f'<h2 id="review-heading">Ringkasan dampak Biaya</h2><p>{state}</p>'
        f'<dl class="review-totals">{cards}</dl>'
        f'<p>PPN Masukan {rupiah(input_tax)} · PPN menjadi biaya {rupiah(sum(x.ppn for x in preview.items)-input_tax)}</p>'
        f'<p>Nomor {_text(preview.nomor)} · {tanggal_tampil(preview.tanggal)}<br>Referensi: {_text(preview.referensi or "—")}</p>'
        +'<p>'+posting_note+'Hak pengkreditan PPN tetap perlu diperiksa terhadap bukti.</p>'
        +'<ol class="review-items">'+''.join(rows)+'</ol>'
        '<details><summary>Rencana jurnal · debit dan kredit seimbang</summary>'
        '<div class="table-wrap" tabindex="0" role="region" aria-label="Rencana jurnal Biaya">'
        '<table><caption>Rencana jurnal dalam rupiah</caption><thead><tr><th scope="col">Akun</th>'
        '<th scope="col">Debit</th><th scope="col">Kredit</th></tr></thead><tbody>'+journal+
        f'</tbody><tfoot><tr><th scope="row">Total</th><td>{rupiah(preview.total)}</td><td>{rupiah(preview.total)}</td></tr>'
        '</tfoot></table></div></details></section>')


def scaffold():
    return (STYLES+'<section class="panel expense-review"><h2>Ringkasan dampak Biaya</h2>'
        '<dl class="review-totals">'+''.join(f'<div><dt>{name}</dt><dd>—</dd></div>'
        for name in ('Total bruto','Dibayar langsung','Utang baru','PPN seluruh item'))+
        '</dl><div class="table-wrap"><table><thead><tr><th>Item</th><th>Penerima</th><th>Jumlah</th></tr></thead></table></div>'
        '<button disabled>Posting draf Biaya</button></section>')


STYLES = """<style>
.expense-review{min-width:0}.expense-review h2{overflow-wrap:anywhere}.review-totals{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0}
.review-totals>div{padding:14px;background:#edf4ef;border-radius:10px}.review-totals dt{color:#496052;font-size:13px}
.review-totals dd{font-size:20px;font-weight:750;margin:4px 0;overflow-wrap:anywhere}
.review-items{list-style:none;padding:0}.review-item{border:1px solid #d5e1d8;border-radius:12px;padding:16px;margin:14px 0}
.review-item h3{font-size:16px;margin:0;overflow-wrap:anywhere;word-break:normal}.review-item p{overflow-wrap:anywhere}.review-item dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.review-item dt{font-size:12px;color:#52665a}.review-item dd{margin:2px 0;font-weight:650;overflow-wrap:anywhere}
.expense-review summary{cursor:pointer;padding:12px 0;font-weight:700}.expense-review caption{text-align:left;padding:12px;font-weight:700}
.expense-review td{font-variant-numeric:tabular-nums;white-space:nowrap}
@media(max-width:900px){.review-totals{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:480px){.review-item dl{grid-template-columns:1fr}.review-totals dd{font-size:17px}}
</style>"""


def inline(preview, labels):
    recovered = sum(x.ppn for x in preview.items if x.snapshot_ppn and x.snapshot_ppn.dapat_dikreditkan)
    cards = ''.join('<div'+(' class="biaya-total"' if name=='Total biaya' else '')+f'><dt>{name}</dt><dd>{rupiah(value)}</dd></div>' for name,value in (
        ('Total biaya',preview.total),('Dibayar sekarang',preview.dibayar),('Utang baru',preview.terutang),
        ('PPN Masukan',recovered),('PPN menjadi biaya',sum(x.ppn for x in preview.items)-recovered)))
    return '<dl class="biaya-inline-totals">'+cards+'</dl><details><summary>Rincian item dan jurnal</summary>'+ringkasan(preview,labels)+'</details>'


def inline_scaffold():
    return '<dl class="biaya-inline-totals">'+''.join('<div'+(' class="biaya-total"' if name=='Total biaya' else '')+f'><dt>{name}</dt><dd>—</dd></div>' for name in ('Total biaya','Dibayar sekarang','Utang baru','PPN Masukan','PPN menjadi biaya'))+'</dl>'
