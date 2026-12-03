"""STANDARD conversion HTML. Module rules remain in SQL, all strings escaped."""
from decimal import Decimal
from urllib.parse import urlencode
from . import konversi_produk as domain
from .produk_web import text,field,select,table
from .persediaan_forms import STYLES,picker,json_data,cancel_control
from .persediaan_web import STYLES as INVENTORY_STYLES
from .konversi_client import SCRIPT
from . import konversi_samping_tampilan as sides_view
from . import simulasi_keuntungan as simulation
from .tampilan_tanggal import tanggal_tampil,waktu_tampil

BASE=domain.BASE
STYLE=INVENTORY_STYLES+STYLES+'''<style>
.conversion .form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.conversion .form-grid>*{min-width:0}.conversion .formula-summary{padding:16px;border:1px solid #bfd1c4;border-radius:12px;background:#f5faf6;overflow-wrap:anywhere}.conversion .formula-summary p{margin:8px 0}.conversion .formula-summary a{display:inline-flex;min-height:44px;align-items:center}.conversion .limits{max-width:78ch}.conversion .cost-grid{display:grid;grid-template-columns:minmax(240px,2fr) minmax(130px,1fr);gap:12px}.conversion .cost-grid>*{min-width:0}.conversion .cost-suggestion{border-left:3px solid #9eb7a6;padding:0 16px}.conversion .impact h3{font-size:1rem;margin:20px 0 6px}.conversion .impact details{margin:8px 0}.conversion .recovery-summary{overflow-wrap:anywhere;padding:16px;border:1px solid #d4b26e;border-radius:12px;background:#fff9ee;margin-bottom:20px}.conversion .actions{display:flex;flex-wrap:wrap;gap:12px;align-items:center}.conversion .actions a{display:inline-flex;min-height:44px;align-items:center}.conversion dt{font-weight:700}.conversion dd{margin:4px 0 16px;overflow-wrap:anywhere}.conversion .policy-choice{max-width:40rem}
@media(max-width:1050px){.conversion .form-grid,.conversion .cost-grid,.conversion .item-grid{grid-template-columns:minmax(0,1fr)}}
</style>'''
LIMITS='Konversi dalam satu gudang: biaya mengikuti bahan aktual dan metode perusahaan. Seluruh bahan bruto harus tersedia sebelum hasil ditambahkan. Hasil samping memakai alokasi nilai biaya eksplisit saat fitur aktif. Produksi anak otomatis, WIP, barang pelanggan dan PadiFlow belum termasuk. Penjualan dan HPP barang dikelola melalui modul Penjualan.'
POLICY_LIMITS='Metode dipilih satu kali untuk perusahaan, dengan perhitungan biaya per barang–gudang. Tidak ada pilihan otomatis. Penggabungan biaya seluruh gudang dan perubahan metode setelah aktivasi belum tersedia.'
POLICY_CONSEQUENCE='Saldo saat aktivasi menjadi saldo biaya peralihan finansial, bukan lot fisik atau rincian pembelian lama. Aktivasi tidak mengubah stok atau jurnal. Dokumen stok yang sudah menjadi dasar tidak dapat langsung diubah/dihapus; pembayaran pembelian tetap dapat dicatat. Selisih GL tetap terlihat dan tidak disesuaikan otomatis.'


def header(tab='konversi'):
    links=[('master','/manufaktur','Produk Manufaktur'),('konversi',BASE,'Konversi Produk'),('pengaturan',domain.SETTINGS,'Pengaturan Metode Biaya'),('stok','/persediaan/kartu-stok','Kartu Stok')]
    return STYLE+'<div class="inventory"><nav class="inventory-tabs" aria-label="Bagian manufaktur">'+''.join('<a href="'+url+'"'+(' aria-current="page"' if key==tab else '')+'>'+label+'</a>' for key,url,label in links)+'</nav></div>'


def method_label(value):return {'FIFO':'FIFO','AVERAGE':'Rata-rata bergerak'}.get(value,value)

def hidden(values,names):return ''.join('<input type="hidden" name="'+name+'" value="'+text(values.get(name,''))+'">' for name in names)


def alert(error):
    return '<div class="error" role="alert" tabindex="-1" id="conversion-error">'+text(error)+'</div><script>document.getElementById("conversion-error").focus()</script>' if error else ''


def row_material(row,n,goods):
    chosen=next((r for r in goods.get('items',[]) if r['value']==row.get('produk')),None)
    units=[(u['code'],u['label']) for u in chosen.get('units',[])] if chosen else []
    if row.get('satuan') and not any(code==row['satuan'] for code,_ in units):units.append((row['satuan'],row['satuan']+' · pilihan sebelumnya'))
    return '<fieldset class="item" data-row><legend>Bahan '+str(n)+'</legend><div class="item-grid">'+picker('bahan_produk','Barang bahan','barang',goods,row.get('produk',''))+select('bahan_satuan','Satuan bahan',[('','Pilih satuan'),*units],row.get('satuan',''),'required')+field('bahan_jumlah','Jumlah aktual dipakai',dict(bahan_jumlah=row.get('jumlah','')),'inputmode="decimal" maxlength="18" required')+'</div><p class="note">Maksimal enam desimal. Nol berarti bahan ini tidak digunakan. SKU berulang dihitung bersama sebelum alokasi biaya.</p><button type="button" class="secondary" data-remove>Hapus baris bahan</button></fieldset>'


def row_cost(row,n,accounts):
    return '<fieldset class="item" data-row><legend>Biaya aktual '+str(n)+'</legend><div class="cost-grid">'+picker('biaya_akun','Akun biaya produksi','akun',accounts,row.get('akun',''))+field('biaya_nilai','Biaya produksi aktual total (Rp)',dict(biaya_nilai=row.get('nilai','')),'inputmode="decimal" maxlength="18" required')+'</div><p class="note">Akun dikreditkan saat konversi. Realisasi biaya dicatat terpisah melalui Biaya; tidak membuat kas atau utang otomatis.</p><button type="button" class="secondary" data-remove>Hapus baris biaya</button></fieldset>'


def impact(s=None,*,policy=False,posted=False,conversion_id=None):
    if not s:return '<h2>'+('Dampak aktivasi' if policy else 'Dampak konversi')+'</h2><p>Lengkapi isian untuk menghitung dampak sebelum Simpan.</p>'
    if policy:
        rows=''.join('<tr><td>'+text(r['akun'])+' · '+text(r.get('nama',''))+'</td><td>'+domain.money(r['stok'])+'</td><td>'+domain.money(r['gl'])+'</td><td>'+domain.money(r['selisih'])+'</td></tr>' for r in s.get('kontrol',[]))
        pairs=''.join('<tr><td>'+text(r['gudang']['kode'])+' · '+text(r['gudang']['nama'])+'</td><td>'+text(r['produk']['sku'])+' · '+text(r['produk']['nama'])+'</td><td>'+text(domain.text_number(r['jumlah']))+'</td><td>'+domain.money(r['nilai'])+'</td></tr>' for r in s.get('pasangan',[]))
        return '<h2>Dampak aktivasi '+text(method_label(s['metode']))+'</h2><p>'+POLICY_CONSEQUENCE+'</p>'+table('Saldo biaya peralihan seluruh gudang',('Gudang','Barang','Jumlah dasar','Nilai'),pairs)+table('Kontrol akun seluruh perusahaan',('Akun','Stok','GL','GL − stok'),rows)
    body='<h2>Dampak konversi</h2><p class="impact-total">Nilai hasil '+domain.money(s['total_hasil'])+' = bahan '+domain.money(s['total_bahan'])+' + biaya produksi aktual '+domain.money(s['total_biaya'])+'.</p><p>Metode '+text(method_label(s['metode']))+' · gudang '+text(s['gudang']['kode'])+' · '+text(s['gudang']['nama'])+'. Kas, utang dan pendapatan tidak berubah.</p>'
    if s.get('rincian_bahan'):
        body+='<details><summary>Rincian isian bahan dan konversi satuan saat dicatat</summary>'+''.join('<p>'+text(r['sku'])+' · '+text(r['nama'])+': '+text(domain.text_number(r['jumlah']))+' '+text(r['satuan'])+' = '+text(domain.text_number(r['jumlah_dasar']))+' '+text(r['dasar'])+'; rasio '+text(r['rasio_satuan'])+':'+text(r['rasio_dasar'])+'</p>' for r in s['rincian_bahan'])+'</details>'
    for material_index,r in enumerate(s['bahan'],1):
        body+='<h3>'+text(r['sku'])+' · '+text(r['nama'])+'</h3><p>Dipakai '+text(domain.text_number(r['jumlah_dasar']))+' '+text(r['dasar'])+'; biaya '+domain.money(r['nilai'])+'. Setelah bahan dipakai, sebelum hasil masuk: '+text(domain.text_number(r['saldo']['jumlah']))+' → '+text(domain.text_number(r['sesudah_jumlah']))+' '+text(r['dasar'])+'; nilai '+domain.money(r['saldo']['nilai'])+' → '+domain.money(r['sesudah_nilai'])+'.</p>'
        if posted and conversion_id:
            body+='<p><a href="'+BASE+'/'+text(conversion_id)+'/sumber?bahan='+str(material_index)+'">Telusuri biaya bahan '+text(r['sku'])+'</a></p>'
        elif r.get('sumber'):body+='<details><summary>Dasar biaya bahan</summary>'+''.join('<p>'+text(c.get('label',c.get('id','Sumber biaya')))+': '+text(domain.text_number(c['jumlah']))+' · '+domain.money(c['nilai'])+'</p>' for c in r['sumber'])+'</details>'
    if s.get('partial'):return body+'<p role="status">Alokasi hasil belum lengkap: '+text(s.get('allocation_error','Lengkapi jumlah, nilai biaya, dan dasar alokasi hasil samping.'))+'</p><p>Simpan belum tersedia; belum ada stok atau jurnal yang dicatat.</p>'
    o=s['hasil'];body+='<h3>Hasil utama</h3><p>'+text(o['sku'])+' · '+text(o['nama'])+': '+text(domain.text_number(o['jumlah_dasar']))+' '+text(o['dasar'])+' · '+domain.money(o['nilai'])+'</p><p>Saldo akhir barang hasil: '+text(domain.text_number(o['saldo']['jumlah']))+' → '+text(domain.text_number(o['sesudah_jumlah']))+' '+text(o['dasar'])+'; nilai '+domain.money(o['saldo']['nilai'])+' → '+domain.money(o['sesudah_nilai'])+'. Sudah termasuk bahan dengan SKU yang sama.</p>'
    body+=sides_view.allocation_impact(s)
    body+=''.join('<p>Biaya produksi aktual '+text(c['akun'])+' · '+text(c['nama'])+': '+domain.money(c['nilai'])+'</p>' for c in s['biaya'])
    journal=''.join('<tr><td>'+text(j['akun'])+' · '+text(j['nama'])+'</td><td>'+domain.money(j['debit'])+'</td><td>'+domain.money(j['kredit'])+'</td></tr>' for j in s.get('jurnal',[]))
    return body+(table('Jurnal tercatat' if posted else 'Jurnal yang akan dicatat',('Akun','Debit','Kredit'),journal) if journal else '<p>Tidak ada jurnal buatan bernilai nol; nilai bersih antar akun adalah nol.</p>')+'<p>Bahan bruto dipakai sebelum hasil ditambahkan. Produksi berjenjang tidak berjalan otomatis.</p>'


def recovery(values,*,policy=False,status_base=None):
    names=('metode',) if policy else ('gudang','tanggal','jumlah_hasil','satuan_hasil','referensi')
    body=hidden(values,names)+('' if policy else hidden(values,tuple(n for n in ('dasar_alokasi',) if n in values)))
    if not policy:
        body+=''.join('<input type="hidden" name="'+prefix+'_'+key+'" value="'+text(row.get(key,''))+'">' for prefix,keys in domain.ALL_ROW_FIELDS.items() for row in values.get(prefix,[]) for key in keys)
    url=status_base or (domain.SETTINGS if policy else BASE)
    return body+'<div class="recovery-summary"><h2>Periksa hasil penyimpanan</h2><p role="status">Penyimpanan sudah dikirim dan hasilnya belum pasti. Isian dikunci. Periksa hasil sebelum mengirim isian yang sama; jangan membuat transaksi baru.</p><p>'+text(values.get('tanggal',''))+' · '+text(values.get('label_produk') or values.get('produk',values.get('metode','')))+' · '+text(values.get('jumlah_hasil',''))+' '+text(values.get('satuan_hasil',''))+'</p>'+('' if policy else '<p>Gudang: '+text(values.get('label_gudang') or values.get('gudang',''))+'</p><p>Bahan '+str(len(values.get('bahan',[])))+' baris; hasil samping '+str(len(values.get('samping',[])))+' baris; biaya aktual '+str(len(values.get('biaya',[])))+' baris. Referensi: '+text(values.get('referensi','') or '—')+'</p>')+'<div class="actions"><a href="'+url+'/status/'+text(values['permintaan'])+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div></div>'


def chooser(company,options=None,*,loading=False,error='',q='',page=1):
    # Both forms are GET: selecting a formula never saves a draft/business event.
    options=options or {}
    filters='<form method="get" action="'+BASE+'/baru">'+hidden(dict(company=str(company)),('company',))+field('q','Cari nama atau SKU formula',dict(q=q),'type="search" maxlength="160"')+'<p><button>Cari formula</button></p></form>'
    paging='<nav class="actions" aria-label="Halaman pilihan formula">'
    if page>1:paging+='<a href="'+BASE+'/baru?'+text(urlencode(dict(company=str(company),q=q,page=page-1)))+'">Sebelumnya</a>'
    if options.get('more'):paging+='<a href="'+BASE+'/baru?'+text(urlencode(dict(company=str(company),q=q,page=page+1)))+'">Berikutnya</a>'
    paging+='</nav>'
    return STYLE+'<div class="inventory conversion stock-form"><section class="panel">'+alert(error)+'<p class="limits">'+LIMITS+'</p>'+filters+'<form method="get" action="'+BASE+'/baru">'+hidden(dict(company=str(company)),('company',))+'<fieldset'+(' disabled' if loading else '')+'>'+select('produk','Produk manufaktur',[('','Pilih formula aktif'),*((r['value'],r['label']) for r in options.get('items',[]))],'','required')+'<p><button>Gunakan formula</button></p></fieldset></form>'+paging+'<p>Memuat formula tidak mengubah stok atau membuat draf. Setelah memilih, periksa jumlah aktual dan simpan sekali.</p><p><a href="/manufaktur">Kelola produk dan formula</a></p></section></div>'


def editor(ident,values,options=None,recipe=None,*,loading=False,error='',snap=None,writable=True,uncertain=False,preserve_inputs=False,correction=None):
    options=options or {};goods=options.get('barang',{});accounts=options.get('akun',{});recipe=recipe or {};values=dict(values)
    fs=recipe.get('snapshot',{});main=fs.get('produk',{});out=fs.get('hasil_utama',{})
    blocked=recipe.get('blocked',False)
    values['label_produk']=(' · '.join(str(main.get(k,'')) for k in ('sku','nama'))).strip(' ·') or values.get('label_produk','')
    values['label_gudang']=next((r['label'] for r in options.get('gudang',{}).get('items',[]) if r['value']==values.get('gudang')),values.get('label_gudang',''))
    summary='<div class="formula-summary"><h2>'+text(main.get('sku','Produk manufaktur'))+' · '+text(main.get('nama',''))+'</h2><p>Formula versi '+text(values.get('revisi_formula',''))+' · hasil rencana '+text(out.get('jumlah') if out.get('jumlah') is not None else 'Belum ditetapkan')+' '+text(out.get('satuan',''))+'</p><a href="'+BASE+'/baru">Ganti formula — mulai formulir baru</a></div>'
    if recipe.get('metode'):summary=summary.replace('</div>','<p>Metode biaya aktif: '+text(method_label(recipe['metode']))+' · per barang–gudang. <a href="'+domain.SETTINGS+'">Lihat pengaturan</a></p></div>')
    if uncertain:summary='<div class="formula-summary"><h2>Isian yang telah dikirim</h2><p>'+text(values.get('label_produk') or values.get('produk',''))+' · formula v'+text(values.get('revisi_formula',''))+'</p><p>Formulir dikunci. Periksa hasil melalui panel di atas sebelum mencoba isian yang sama.</p></div>'
    if correction:
        summary='<h2>Ubah Konversi '+text(correction['nomor'])+'</h2><p>Gudang, tanggal, produk utama dan versi formula asal tetap. Sesuaikan aktual yang salah; semua dampak diperiksa sebelum satu Simpan.</p>'+summary.replace('<a href="'+BASE+'/baru">Ganti formula — mulai formulir baru</a>','')
    if blocked and preserve_inputs:return blocked_submission(values,options,recipe,error)
    if blocked:return STYLE+'<div class="inventory conversion"><section class="panel">'+summary+'<p role="alert" class="error">'+text(recipe['reason'])+'</p><p>Konversi tidak dapat disimpan dan tidak ada stok/jurnal berubah.</p><a href="'+BASE+'">Kembali ke konversi</a></section></div>'
    units=next((r.get('units',[]) for r in options.get('formula',{}).get('items',[]) if r['value']==values.get('produk')),[])
    # Main output units supplied by formula lookup; preserve current on failed response.
    if not units:units=recipe.get('output_units',[])
    if values.get('satuan_hasil') and not any(u['code']==values['satuan_hasil'] for u in units):units=[dict(code=values['satuan_hasil'],label=values['satuan_hasil']),*units]
    controls='<p>Siapkan pemetaan akun bahan dan hasil pada <a href="/persediaan/barang">Barang Persediaan</a>. Bahan nol tidak menghabiskan sumber biaya.</p><div class="form-grid">'+picker('gudang','Gudang bahan dan hasil','gudang',options.get('gudang',{}),values.get('gudang',''))+field('tanggal','Tanggal konversi (DD-MM-YYYY)',values,'inputmode="numeric" maxlength="10" required placeholder="DD-MM-YYYY"')+field('jumlah_hasil','Jumlah aktual hasil utama',values,'inputmode="decimal" maxlength="18" required')+select('satuan_hasil','Satuan hasil utama',[(u['code'],u['label']) for u in units],values.get('satuan_hasil',''),'required')+'</div>'+field('referensi','Referensi (opsional)',values,'maxlength="240"')
    if correction:
        controls='<dl><dt>Gudang</dt><dd>'+text(values['label_gudang'])+'</dd><dt>Tanggal efektif</dt><dd>'+text(values['tanggal'])+'</dd></dl>'+hidden(values,('gudang','tanggal'))+field('jumlah_hasil','Jumlah aktual hasil utama',values,'inputmode="decimal" maxlength="18" required')+select('satuan_hasil','Satuan hasil utama',[(u['code'],u['label']) for u in units],values.get('satuan_hasil',''),'required')+field('referensi','Referensi (opsional)',values,'maxlength="240"')
    rows=values.get('bahan') or [dict(produk='',jumlah='',satuan='')]
    ingredients='<h2>Bahan aktual</h2><p>Formula hanya mengisi awal. Mengubah jumlah hasil tidak mengubah bahan secara otomatis; sesuaikan pemakaian aktual di bawah. Nol berarti tidak digunakan.</p><div data-items>'+''.join(row_material(r,n+1,goods) for n,r in enumerate(rows))+'</div><template data-item-template>'+row_material(dict(produk='',satuan='',jumlah=''),1,goods)+'</template><button type="button" class="secondary" data-add>Tambah bahan</button>'
    plan=recipe.get('planned',[])
    suggestion=('<div class="cost-suggestion"><h3>Biaya rencana dari formula</h3>'+''.join('<p>'+text(p['akun'])+' · '+text(p['nama'])+': '+domain.money(int(Decimal(p['nilai_rupiah'])*100))+'</p>' for p in plan)+'<button type="button" class="secondary" data-use-plan>Gunakan biaya rencana sebagai biaya aktual</button><p data-plan-status role="status">Belum dimasukkan sebagai biaya aktual. Tombol ini tidak menimpa baris aktual yang sudah diisi.</p></div>') if plan else '<p>Tidak ada biaya rencana pada formula.</p>'
    costs='<h2>Biaya produksi aktual</h2><p>Opsional. Masukkan hanya biaya produksi aktual yang dikonfirmasi, terpisah dari nilai bahan.</p>'+suggestion+'<script type="application/json" data-planned-costs>'+json_data(plan)+'</script><div data-costs>'+''.join(row_cost(r,n+1,accounts) for n,r in enumerate(values.get('biaya',[])))+'</div><template data-cost-template>'+row_cost(dict(akun='',nilai=''),1,accounts)+'</template><button type="button" class="secondary" data-add-cost>Tambah biaya aktual</button>'
    if values.get('kontrak')=='konversi-multioutput30-v1':
        controls=controls.replace(field('jumlah_hasil','Jumlah aktual hasil utama',values,'inputmode="decimal" maxlength="18" required'),'').replace(select('satuan_hasil','Satuan hasil utama',[(u['code'],u['label']) for u in units],values.get('satuan_hasil',''),'required'),'')
        required={r['produk'] for r in fs.get('hasil_samping',[])}
        costs+=sides_view.section(values,goods,required,units,snapshot=snap)
    impact_html=impact(snap)
    if correction:
        impact_html=correction.get('comparison','')+('<details data-correction-calculation><summary>Rincian perhitungan setelah membalik konversi asal dan jurnal pengganti</summary><p>Saldo pada rincian ini adalah saldo yang dipulihkan setelah konversi asal dibalik, bukan saldo gudang saat ini. Simpan juga mencatat jurnal pembalik asal pada tanggal yang sama.</p>'+impact_html.replace('Jurnal yang akan dicatat','Jurnal pengganti yang akan dicatat')+'</details>' if snap else '')
    disabled=loading or uncertain
    form='<form method="post" action="'+BASE+'/simpan/'+str(ident)+'" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-writable="'+('1' if writable else '0')+'">'+hidden(values,('csrf','company','permintaan','fingerprint','produk','revisi_formula','label_produk','label_gudang')+tuple(n for n in ('kontrak',) if n in values))+'<script type="application/json" data-choices>'+json_data({k:v.get('items',[]) for k,v in options.items()})+'</script><fieldset'+(' disabled' if disabled else '')+'>'+summary+controls+ingredients+costs+'<section class="impact" data-impact aria-live="polite">'+impact_html+'</section><div class="actions"><button type="submit" name="aksi" value="hitung" class="secondary" data-preview formnovalidate>Hitung dampak</button><button type="submit" data-save'+('' if writable and values.get('fingerprint') and not disabled else ' disabled')+'>Simpan Konversi</button>'+cancel_control(BASE,uncertain=uncertain)+'<button type="button" class="secondary" data-open-simulation hidden>Simulasi keuntungan (opsional)</button></div><noscript><p>Hitung dampak hanya membaca. Simpan membukukan stok dan jurnal secara atomik. Pencarian dan tambahan baris memerlukan JavaScript.</p></noscript></fieldset>'+(recovery(values,status_base=BASE+'/aksi' if correction else None) if uncertain else '')+'</form>'+SCRIPT
    if correction:
        form=form.replace(BASE+'/simpan/'+str(ident),BASE+'/aksi/'+str(ident)+'/simpan',1).replace('data-loading=', 'data-status-base="'+BASE+'/aksi/status/" data-loading=',1)
        form=form.replace('<script type="application/json" data-choices>',hidden(values,('sumber','jenis'))+'<script type="application/json" data-choices>',1)
        form=form.replace('>Simpan Konversi</button>','>Simpan Perubahan</button>').replace('href="'+BASE+'" data-stock-cancel','href="'+BASE+'/'+text(values['sumber'])+'" data-stock-cancel')
        form=form.replace('href="'+BASE+'">Batal','href="'+BASE+'/'+text(values['sumber'])+'">Batal')
    if uncertain:
        recovered=recovery(values,status_base=BASE+'/aksi' if correction else None)
        assert form.count(recovered)==1
        form=form.replace(recovered,'',1).replace('<fieldset disabled>',recovered+'<fieldset disabled>',1)
    return STYLE+'<div class="inventory conversion stock-form"><section class="panel">'+alert(error)+'<p class="limits">'+LIMITS+'</p>'+('' if writable else '<p role="status">Penyimpanan konversi sedang dijeda.</p>')+form+('' if uncertain else simulation.panel(snap,values.get('fingerprint','')))+'</section></div>'


def settings_editor(ident,values,*,loading=False,error='',snap=None,current=None,writable=True,uncertain=False):
    if current:return STYLE+'<div class="inventory conversion"><section class="panel"><h2>Metode biaya aktif: '+text(method_label(current['metode']))+'</h2><p>'+POLICY_LIMITS+'</p><p>'+POLICY_CONSEQUENCE+'</p><p>Aktif sejak '+text(tanggal_tampil(current['tanggal']))+'. Perubahan metode belum tersedia.</p><a href="'+BASE+'/baru">Tambah Konversi</a></section></div>'
    disabled=loading or uncertain
    form='<form method="post" action="'+domain.SETTINGS+'/simpan/'+str(ident)+'" data-kind="policy" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-writable="'+('1' if writable else '0')+'">'+hidden(values,('csrf','company','permintaan','fingerprint','tanggal'))+'<script type="application/json" data-choices>{}</script><fieldset'+(' disabled' if disabled else '')+'><div class="policy-choice">'+select('metode','Metode biaya persediaan',[('','Pilih metode (wajib)'),('fifo','FIFO — biaya sumber tertua lebih dahulu'),('average','Rata-rata bergerak — pool barang per gudang')],values.get('metode',''),'required')+'</div><p>FIFO mengikuti umur finansial sumber asal; transfer tidak mengubah urutan asal. Rata-rata bergerak memakai nilai/saldo tersisa dalam gudang yang sama.</p><p>Aktivasi langsung pada '+text(values.get('tanggal',''))+' (Asia/Jakarta), setelah pemeriksaan saldo terkini.</p><section class="impact" data-impact aria-live="polite">'+impact(snap,policy=True)+'</section><div class="actions"><button type="submit" name="aksi" value="hitung" class="secondary" data-preview formnovalidate>Periksa dampak aktivasi</button><button type="submit" data-save'+('' if writable and values.get('fingerprint') and not disabled else ' disabled')+'>Aktifkan metode biaya</button>'+cancel_control(BASE,uncertain=uncertain)+'</div></fieldset>'+(recovery(values,policy=True) if uncertain else '')+'</form>'+SCRIPT
    if uncertain:
        recovered=recovery(values,policy=True)
        assert form.count(recovered)==1
        form=form.replace(recovered,'',1).replace('<fieldset disabled>',recovered+'<fieldset disabled>',1)
    return STYLE+'<div class="inventory conversion stock-form"><section class="panel">'+alert(error)+'<h2>Pengaturan metode biaya</h2><p>'+POLICY_LIMITS+'</p><p class="notice">'+POLICY_CONSEQUENCE+'</p>'+form+'</section></div>'


def detail(row):
    s=row['snapshot'];journal=row.get('jurnal')
    return '<div class="inventory conversion"><section class="panel"><h2>'+text(row['nomor'])+'</h2><dl><dt>Tanggal</dt><dd>'+text(tanggal_tampil(row['tanggal']))+'</dd><dt>Formula</dt><dd>'+text(s['formula']['sku'])+' · '+text(s['formula']['nama'])+' · versi '+text(s['formula']['revisi'])+'</dd><dt>Gudang</dt><dd>'+text(s['gudang']['kode'])+' · '+text(s['gudang']['nama'])+'</dd><dt>Referensi</dt><dd>'+text(row['referensi'] or '—')+'</dd></dl><p><a href="'+BASE+'/'+text(row['id'])+'/sumber">Telusuri biaya bahan</a></p>'+impact(s,posted=True,conversion_id=row['id'])+('<p><a href="/jurnal/'+str(journal)+'">Buka jurnal</a></p>' if journal else '<p>Tidak ada jurnal karena nilai bersih antar akun nol.</p>')+'<p><a href="/persediaan/kartu-stok">Buka Kartu Stok</a></p><p>Dicatat '+text(waktu_tampil(row['waktu']))+'. Sumber biaya dan versi formula dipertahankan. Ubah/Hapus konversi belum tersedia pada tahap ini.</p></section></div>'


def blocked_submission(values,options,recipe,error):
    """A failed stale form remains copyable, with no posting action for an unsupported recipe."""
    labels={x['value']:x['label'] for x in options.get('barang',{}).get('items',[])}
    materials=''.join('<tr><td>'+text(labels.get(x['produk'],x['produk']))+'</td><td>'+text(x['jumlah'])+'</td><td>'+text(x['satuan'])+'</td></tr>' for x in values.get('bahan',[]))
    costs=''.join('<tr><td>'+text(x['akun'])+'</td><td>'+text(x['nilai'])+'</td></tr>' for x in values.get('biaya',[]))
    sides=''.join('<tr><td>'+text(labels.get(x['produk'],x['produk']))+'</td><td>'+text(x['jumlah'] if x['jumlah']!='' else 'Belum diisi')+'</td><td>'+text(x['satuan'])+'</td><td>'+text(x['nilai'] if x['nilai']!='' else 'Belum ditetapkan')+'</td></tr>' for x in values.get('samping',[]))
    extra=('<p>Jenis isian: hasil utama dan samping. Formula saat diisi: versi '+text(values.get('revisi_formula',''))+'; formula saat ini: versi '+text(recipe.get('version','—'))+'.</p><p>Dasar alokasi yang diisi: '+text(values.get('dasar_alokasi','') or 'Belum diisi')+'</p>'+table('Hasil samping aktual yang belum tersimpan',('Barang','Jumlah','Satuan','Nilai biaya total (Rp)'),sides)) if values.get('kontrak')=='konversi-multioutput30-v1' else ''
    return STYLE+'<div class="inventory conversion stock-form"><section class="panel">'+alert(error)+'<h2>Isian belum tersimpan tetap tersedia</h2><p role="alert">'+text(recipe['reason'])+'</p><p>Formula berubah setelah formulir dibuka. Isian di bawah dipertahankan untuk dibaca atau disalin; tidak ada perubahan stok atau jurnal.</p><dl><dt>Produk / gudang</dt><dd>'+text(values.get('label_produk') or values.get('produk',''))+' · '+text(values.get('label_gudang') or values.get('gudang',''))+'</dd><dt>Tanggal</dt><dd>'+text(values.get('tanggal',''))+'</dd><dt>Referensi</dt><dd>'+text(values.get('referensi','') or '—')+'</dd><dt>Hasil aktual</dt><dd>'+text(values.get('jumlah_hasil',''))+' '+text(values.get('satuan_hasil',''))+'</dd></dl>'+table('Bahan aktual yang belum tersimpan',('Barang','Jumlah','Satuan'),materials)+table('Biaya aktual yang belum tersimpan',('Akun','Nilai total (Rp)'),costs)+extra+'<div class="actions"><a href="'+BASE+'/baru?produk='+text(values.get('produk',''))+'">Periksa formula terbaru — mulai formulir baru</a><a href="'+BASE+'">Kembali ke konversi</a></div></section></div>'
