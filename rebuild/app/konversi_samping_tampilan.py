"""Additional output cards; product/formula data is never hard-coded."""
from .produk_web import text,field,select
from .persediaan_forms import picker
from . import konversi_produk as domain

def row_output(row,n,goods,*,fixed=False):
    chosen=next((r for r in goods.get('items',[]) if r['value']==row.get('produk')),None)
    units=[(u['code'],u['label']) for u in chosen.get('units',[])] if chosen else []
    if row.get('satuan') and not any(code==row['satuan'] for code,_ in units):units.append((row['satuan'],row['satuan']+' · pilihan sebelumnya'))
    product=('<p>Hasil formula: '+text(chosen['label'] if chosen else row.get('produk',''))+'</p><input type="hidden" name="samping_produk" value="'+text(row.get('produk',''))+'">') if fixed else picker('samping_produk','Barang hasil samping','barang',goods,row.get('produk',''))
    controls=product+select('samping_satuan','Satuan hasil samping',[('','Pilih satuan'),*units],row.get('satuan',''),'required')+field('samping_jumlah','Jumlah aktual hasil samping',dict(samping_jumlah=row.get('jumlah','')),'inputmode="decimal" maxlength="18" required')+field('samping_nilai','Nilai biaya yang dialokasikan (Rp total)',dict(samping_nilai=row.get('nilai','')),'inputmode="decimal" maxlength="18" required')
    action='<button type="button" class="secondary" data-zero-side>Nyatakan tidak dihasilkan</button>' if fixed else '<button type="button" class="secondary" data-remove>Hapus baris tambahan</button>'
    return '<fieldset class="item" data-row'+(' data-formula-side' if fixed else '')+'><legend>Hasil samping '+str(n)+'</legend><div class="item-grid">'+controls+'</div><p class="note">Jumlah dan biaya kosong belum ditetapkan. Tulis 0 dan 0 secara eksplisit jika tidak dihasilkan.</p>'+action+'</fieldset>'

def section(values,goods,required,units,snapshot=None):
    controls=field('jumlah_hasil','Jumlah aktual hasil utama',values,'inputmode="decimal" maxlength="18" required')+select('satuan_hasil','Satuan hasil utama',[(u['code'],u['label']) for u in units],values.get('satuan_hasil',''),'required')
    basis='<h2>Dasar biaya bahan aktual</h2><p>Lengkapi bahan dan gudang untuk menghitung biaya yang tersedia sebelum mengalokasikan hasil.</p>'
    main_cost='Belum dihitung'
    if snapshot:
        basis='<h2>Dasar biaya bahan aktual</h2><p>Bahan '+domain.money(snapshot['total_bahan'])+' + biaya produksi aktual '+domain.money(snapshot['total_biaya'])+' = biaya tersedia '+domain.money(snapshot['total_hasil'])+'.</p>'
        main_cost='Belum dialokasikan' if snapshot.get('partial') else domain.money(snapshot['hasil']['nilai'])
    body='<section class="impact" data-cost-basis aria-live="polite">'+basis+'</section><h2>Hasil aktual</h2><fieldset class="item"><legend>Hasil utama</legend><div class="form-grid">'+controls+'</div><p>Nilai biaya hasil utama: <strong data-main-cost>'+text(main_cost)+'</strong>. Sisa setelah alokasi hasil samping, mengikuti total biaya bahan aktual dan biaya produksi aktual.</p></fieldset>'
    body+='<p>Setiap hasil dari formula harus diputuskan. Gunakan Nyatakan tidak dihasilkan untuk mencatat nol secara eksplisit. Hasil tambahan boleh ditambahkan; SKU hasil harus berbeda, tetapi bahan boleh memakai SKU yang juga menjadi hasil.</p><div data-samping>'+''.join(row_output(r,n+1,goods,fixed=r.get('produk') in required) for n,r in enumerate(values.get('samping',[])))+'</div><template data-side-template>'+row_output(dict(produk='',satuan='',jumlah='',nilai=''),1,goods)+'</template><button type="button" class="secondary" data-add-side>Tambah hasil samping aktual</button>'
    body+=field('dasar_alokasi','Dasar alokasi biaya hasil samping',values,'maxlength="480"')+'<p>Catat dasar pembagian biaya sesuai kebijakan perusahaan. Nilai di atas adalah biaya total, bukan harga jual. Sisa biaya hasil utama dihitung otomatis; semua nilai terlihat sebelum Simpan.</p>'
    return body

def allocation_impact(s):
    if not s.get('alokasi'):return ''
    allocation=s['alokasi'];body='<h3>Alokasi nilai biaya eksplisit</h3><p>Dasar: '+text(allocation['dasar'] or 'Satu hasil utama')+'. Hasil samping '+domain.money(allocation['total_samping'])+'; sisa untuk hasil utama '+domain.money(allocation['nilai_utama'])+'.</p>'
    for r in s['hasil_samping']:
        body+='<h3>Hasil samping: '+text(r['sku'])+' · '+text(r['nama'])+'</h3>'
        if r.get('tidak_dihasilkan'):body+='<p>Dinyatakan tidak dihasilkan: jumlah 0, nilai biaya 0; tidak ada gerakan stok.</p>';continue
        body+='<p>'+text(domain.text_number(r['jumlah']))+' '+text(r['satuan'])+' = '+text(domain.text_number(r['jumlah_dasar']))+' '+text(r['dasar'])+' · '+domain.money(r['nilai'])+'</p><p>Saldo akhir: '+text(domain.text_number(r['saldo']['jumlah']))+' → '+text(domain.text_number(r['sesudah_jumlah']))+' '+text(r['dasar'])+'; nilai '+domain.money(r['saldo']['nilai'])+' → '+domain.money(r['sesudah_nilai'])+'. Sudah termasuk bahan dengan SKU yang sama.</p>'
    return body
