"""Shared commercial document presentation: bounded fields, money and interactions."""
from decimal import Decimal
import re
from uuid import uuid4
from . import penawaran as domain, isian_tanggal, penjualan_navigasi as sales
from .produk_web import text, table
from .persediaan_forms import json_data
from .tampilan_tanggal import tanggal_tampil, waktu_tampil

STYLE = '''<style>
.quote-ui{min-width:0;color:var(--ink)}.quote-ui .quote-note{color:var(--muted);font-size:14px;max-width:78ch}.quote-ui .quote-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 20px}.quote-ui .quote-fields>*{min-width:0}.quote-ui .quote-wide{grid-column:1/-1}.quote-ui input,.quote-ui select,.quote-ui textarea{font:inherit;font-size:16px;color:var(--ink);background:var(--surface);border:1px solid var(--line);min-width:0;max-width:100%}.quote-ui textarea{display:block;width:100%;min-height:80px;border-radius:9px;padding:10px 12px;resize:vertical}.quote-ui fieldset{min-width:0;margin:0;padding:0;border:0}.quote-ui .quote-item{border:1px solid var(--line);padding:16px 18px 18px;border-radius:12px;margin:20px 0;background:var(--surface)}.quote-ui .quote-item legend{font-weight:750;padding:0 7px}.quote-ui .quote-item-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0 16px}.quote-ui .quote-item-grid>*{min-width:0}.quote-ui .quote-span2{grid-column:span 2}.quote-ui .quote-actions{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:20px 0 0}.quote-ui .quote-actions a{display:inline-flex;align-items:center;min-height:44px}.quote-ui button.secondary{background:var(--soft);color:var(--link);border:1px solid var(--line)}.quote-ui .quote-check{display:flex;align-items:center;gap:10px;min-height:44px;font-weight:500}.quote-ui .quote-check input{display:inline-block;width:20px;height:20px;min-height:20px;margin:0;flex:none}.quote-ui .quote-picker-search{display:flex;gap:10px;align-items:end;flex-wrap:wrap;margin-top:8px}.quote-ui .quote-picker-search label{flex:1;min-width:120px;margin:0}.quote-ui .quote-picker-search button{background:var(--soft);color:var(--link);border:1px solid var(--line)}.quote-ui .quote-picker details{margin-top:6px}.quote-ui summary{cursor:pointer;min-height:44px;align-content:center;color:var(--link)}.quote-ui .quote-pick-pages{display:flex;gap:12px;flex-wrap:wrap;margin-top:8px}.quote-ui .quote-pick-pages button{background:var(--soft);color:var(--link);border:1px solid var(--line)}.quote-ui .quote-impact{padding:18px 20px;border:1px solid var(--line);background:var(--soft);border-radius:12px;margin-top:24px}.quote-ui .quote-impact h2{margin-bottom:8px}.quote-ui .quote-breakdown{display:flex;flex-wrap:wrap;gap:4px 16px}.quote-ui .quote-breakdown>span{min-width:0;max-width:100%}.quote-ui .quote-money,.quote-ui .quote-tax{white-space:nowrap;font-variant-numeric:tabular-nums}.quote-ui .quote-total{font-weight:750;font-variant-numeric:tabular-nums;white-space:nowrap;font-size:22px}.quote-ui .quote-alert{padding:16px;color:var(--alert);background:var(--alert-bg);border-left:4px solid var(--alert);border-radius:4px;margin:0 0 20px;overflow-wrap:anywhere}.quote-ui .quote-alert:focus-visible{outline:3px solid var(--focus);outline-offset:3px}.quote-ui .quote-submitted{padding:16px;border:1px solid var(--line);background:var(--soft);border-radius:10px}.quote-ui .quote-lines table{min-width:820px}.quote-ui .quote-lines td:nth-child(n+2),.quote-ui .quote-lines th:nth-child(n+2){white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}.quote-ui .quote-lines td:first-child{min-width:240px;max-width:420px;overflow-wrap:anywhere}.quote-ui .quote-lines small{display:block;white-space:pre-wrap;color:var(--muted)}.quote-ui .quote-meta{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px 24px;margin:22px 0}.quote-ui .quote-meta div{min-width:0}.quote-ui .quote-meta dt{font-size:13px;font-weight:650;color:var(--muted)}.quote-ui .quote-meta dd{margin:4px 0 0;overflow-wrap:anywhere;white-space:pre-wrap}.quote-ui .quote-evidence{margin-top:24px;border-top:1px solid var(--line);padding-top:12px}.quote-ui .quote-evidence table{min-width:640px}.quote-ui .quote-status-form{display:flex;align-items:end;gap:12px;flex-wrap:wrap;margin:16px 0}.quote-ui .quote-status-form label{max-width:340px;flex:1;min-width:180px;margin:0}.quote-ui .quote-nowrap{white-space:nowrap;font-variant-numeric:tabular-nums}.quote-ui .quote-list table{min-width:760px}.quote-ui .quote-list td:last-child,.quote-ui .quote-list th:last-child{text-align:right}.quote-ui .quote-danger{color:var(--alert)}html body main .quote-ui a.quote-danger{color:var(--alert)!important}.quote-ui button.quote-delete{background:var(--alert);color:var(--surface);border:1px solid var(--alert)}.quote-ui [aria-invalid=true]{border-color:var(--alert);outline:2px solid var(--alert);outline-offset:1px}.quote-ui .quote-field-error{color:var(--alert);font-size:14px}html[data-theme=dark] main .quote-ui button.quote-delete{background:var(--alert)!important;color:var(--surface)!important;border-color:var(--alert)!important}html[data-theme=dark] main .quote-ui [aria-invalid=true]{border-color:var(--alert)!important}.quote-ui .quote-hidden{display:none}.quote-ui button[aria-disabled=true],.quote-ui a[aria-disabled=true]{opacity:.6;cursor:wait}.quote-ui :focus-visible{outline:3px solid var(--focus);outline-offset:3px}
@media(max-width:760px){.quote-ui .quote-fields,.quote-ui .quote-item-grid,.quote-ui .quote-meta{grid-template-columns:minmax(0,1fr)}.quote-ui .quote-span2,.quote-ui .quote-wide{grid-column:auto}.quote-ui .quote-item{padding:12px}.quote-ui .quote-impact{padding:16px}.quote-ui .quote-actions{align-items:stretch}.quote-ui .quote-actions [data-quote-save]{width:100%}.quote-ui .quote-total{font-size:20px}}
/* Contain long native choices; leave 6px for the 3px focus ring plus offset. */
.quote-ui .quote-picker>label{overflow:hidden;padding:6px;margin:-6px}
</style>'''

def money(minor):
    value = Decimal(str(minor or 0)) / 100
    return 'Rp '+format(value, ',.2f').replace(',', '\x00').replace('.', ',').replace('\x00', '.')

def hidden(name, value):
    return '<input type="hidden" name="'+text(name)+'" value="'+text(value)+'">'

def field(name, label, value='', attrs=''):
    return '<label>'+text(label)+'<input name="'+text(name)+'" value="'+text(value)+'" '+attrs+'></label>'

def select(name, label, options, value='', attrs=''):
    return '<label>'+text(label)+'<select name="'+text(name)+'" '+attrs+'>'+''.join('<option value="'+text(code)+'"'+(' selected' if str(code)==str(value) else '')+'>'+text(title)+'</option>' for code,title in options)+'</select></label>'

def textarea(name, label, value, limit):
    return '<label>'+text(label)+'<textarea name="'+text(name)+'" maxlength="'+str(limit)+'">'+text(value)+'</textarea></label>'

def picker(name, label, kind, choices, value='', *, required=True):
    choices = choices or {}
    items = list(choices.get('items', []))
    if value and not any(str(i['value'])==str(value) for i in items):
        items.insert(0,dict(value=value,label='Pilihan sebelumnya · '+str(value),data={}))
    options = '<option value="">'+('Tanpa PPN' if kind=='ppn' else 'Pilih '+text(label.lower()))+'</option>'
    for item in items:
        options += '<option value="'+text(item['value'])+'"'+(' selected' if str(item['value'])==str(value) else '')+' data-choice="'+text(json_data(item.get('data',{})))+'">'+text(item['label'])+'</option>'
    return ('<div class="quote-picker" data-quote-picker data-kind="'+text(kind)+'"><label>'+text(label)+'<select name="'+text(name)+'"'+(' required' if required else '')+'>'+options+'</select></label>'
        +'<details><summary>Cari '+text(label.lower())+'</summary><div class="quote-picker-search"><label>Kata pencarian<input type="search" data-quote-query maxlength="160" autocomplete="off"></label><button type="button" data-quote-search>Cari</button></div>'
        +'<div class="quote-pick-pages"><button type="button" data-quote-previous disabled>Sebelumnya</button><button type="button" data-quote-next'+('' if choices.get('more') else ' disabled')+'>Berikutnya</button></div><small data-quote-pick-status role="status">Pencarian tidak mengubah pilihan saat ini.</small></details></div>')

def item_editor(row, index, opts):
    prefix = 'item.'+str(index)+'.'
    chosen = next((i for i in opts.get('produk',{}).get('items',[]) if str(i['value'])==str(row.get('produk',''))), {})
    product = chosen.get('data', {})
    units = [(str(u.get('value',u.get('code',''))),u.get('label',u.get('value',u.get('code','')))) for u in product.get('satuan',[])]
    if row.get('satuan') and not any(k==row['satuan'] for k,_ in units): units.insert(0,(row['satuan'],row['satuan']))
    return ('<fieldset class="quote-item" data-quote-row><legend>Produk '+str(index+1)+'</legend>'
        +hidden(prefix+'id',row.get('id') or str(uuid4()))+hidden(prefix+'produk_revisi',row.get('produk_revisi',''))
        +'<div class="quote-item-grid"><div class="quote-span2">'+picker(prefix+'produk','Produk','produk',opts.get('produk'),row.get('produk',''))+'</div>'
        +select(prefix+'satuan','Satuan',[('','Pilih satuan'),*units],row.get('satuan',''),'required')
        +'<div class="quote-wide">'+textarea(prefix+'deskripsi','Deskripsi (opsional)',row.get('deskripsi',''),1000)+'</div>'
        +field(prefix+'jumlah','Jumlah',row.get('jumlah',''),'required inputmode="decimal" maxlength="24" pattern="[0-9]+([.][0-9]{1,6})?"')
        +field(prefix+'harga','Harga per satuan (Rp)',row.get('harga',''),'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
        +select(prefix+'diskon_jenis','Jenis diskon',[('persen','Persen (%)'),('nominal','Nominal per baris (Rp)')],row.get('diskon_jenis','persen'))
        +field(prefix+'diskon','Diskon',row.get('diskon','0'),'required inputmode="decimal" maxlength="18" pattern="[0-9]+([.][0-9]{1,2})?"')
        +'<div class="quote-span2">'+picker(prefix+'versi_ppn','PPN','ppn',opts.get('ppn'),row.get('versi_ppn',''),required=False)+'</div></div>'
        +'<div class="quote-actions"><button type="button" class="secondary" data-quote-remove>Hapus baris '+str(index+1)+'</button></div></fieldset>')

def error_name(value):
    top={'pelanggan','tanggal','jatuh_tempo','termin','referensi','harga_termasuk_pajak','pesan'}
    if value in top:return value
    match=re.fullmatch(r'item ([1-9][0-9]?) (.*)',str(value))
    if not match or not 1<=int(match[1])<=domain.MAX_ITEMS:return ''
    key={'PPN':'versi_ppn','identitas':'produk','produk_revisi':'produk'}.get(match[2],match[2])
    if key not in domain.ITEM:return ''
    return 'item.'+str(int(match[1])-1)+'.'+key

def _meta(pairs):
    return '<dl class="quote-meta">'+''.join('<div><dt>'+text(k)+'</dt><dd>'+text(v)+'</dd></div>' for k,v in pairs)+'</dl>'

def _lines(snap, label="Penawaran"):
    raw_rows={r['id']:r for r in snap['isian']['item']}; rows=''
    for item in snap['item']:
        raw=raw_rows[item['id']];master=item['master']
        rows+='<tr><td>'+text(master.get('sku',''))+' · '+text(master.get('nama',''))+'<small>'+text(raw.get('deskripsi',''))+'</small></td><td>'+text(raw['jumlah'])+' '+text(master['satuan'])+'</td><td>'+money(Decimal(raw['harga'])*100)+'</td><td>'+money(item['diskon_minor'])+'</td><td>'+money(item['ppn_minor'])+'</td><td>'+money(item['total_minor'])+'</td></tr>'
    return '<div class="quote-lines">'+table('Rincian '+label,('Produk / deskripsi','Jumlah','Harga per satuan','Diskon','PPN','Total'),rows)+'</div>'

class CommercialView:
    def __init__(self, domain, script, *, label, group):
        if label not in ('Penawaran','Pemesanan') or group not in ('penawaran','pemesanan'):
            raise ValueError('Unsupported commercial presentation')
        self.domain=domain;self.base=domain.BASE;self.script=script;self.label=label;self.group=group

    def copy(self, literal):
        # Only developer-authored copy enters here; document data stays escaped separately.
        return literal.replace('Penawaran',self.label).replace('penawaran',self.label.lower())

    def status_controls(self,revisi,values):
        if revisi:
            return hidden('status',values.get('status','draf'))+'<p class="quote-note">Status tetap '+text(self.domain.STATES.get(values.get('status'),'Draf'))+' saat perubahan disimpan.</p>'
        return select('status','Status setelah disimpan',[('draf','Draf'),('terkirim','Sudah dikirim ke pelanggan')],values.get('status','draf'))+'<p class="quote-note">Pilihan “Sudah dikirim” hanya mencatat status. Lajur tidak mengirim email atau pesan kepada pelanggan.</p>'

    def source_info(self,values):
        return ''

    def impact(self, snap=None):
        if not snap:
            return self.copy('<h2>Ringkasan Penawaran</h2><p>Lengkapi pelanggan dan produk untuk melihat nilai penawaran.</p><p class="quote-note">Penawaran tidak mengubah stok, HPP, piutang, kas/bank, atau jurnal.</p>')
        return self.copy('<h2>Ringkasan Penawaran</h2><p class="quote-total" data-quote-total>')+money(snap['total_minor'])+'</p><p class="quote-breakdown"><span>Nilai sebelum PPN <span class="quote-money">'+money(snap['neto_minor'])+'</span></span> <span class="quote-tax">PPN <span class="quote-money">'+money(snap['ppn_minor'])+self.copy('</span></span></p><p class="quote-note">Penawaran tidak mengubah stok, HPP, piutang, kas/bank, atau jurnal.</p>')

    def editor(self, ident, values, opts=None, *, error='', error_field='', snap=None, loading=False, uncertain=False):
        opts = opts or {}; raw=values.get('raw') or {}; revisi=int(values.get('revisi') or 0)
        cancel=self.base+'/'+str(ident) if revisi else self.base
        if loading:
            # Stream scaffolds remain hidden in the DOM. They must not own a form,
            # field IDs/names, or scripts that could bind instead of the live form.
            skeleton=self.copy('<div class="quote-ui"><section class="panel" data-quote-skeleton aria-busy="true"><h2>Informasi Penawaran</h2><fieldset disabled><div class="quote-fields">')
            for label in ('Pelanggan','Tanggal transaksi','Jatuh tempo (opsional)','Termin (opsional)','Referensi (opsional)'):
                skeleton+='<label>'+label+'<input aria-label="'+label+'" placeholder="Memuat…"></label>'
            skeleton+='</div><h2>Rincian produk</h2><div class="quote-item"><label>Produk<select aria-label="Produk"><option>Memuat pilihan…</option></select></label><div class="quote-fields"><label>Jumlah<input aria-label="Jumlah"></label><label>Harga per satuan (Rp)<input aria-label="Harga per satuan"></label></div></div><section class="quote-impact">'+self.impact()+self.copy('</section><div class="quote-actions"><button type="button" disabled>Simpan Penawaran</button></div></fieldset><div class="quote-actions"><a href="')+text(cancel)+'">Batal</a></div></section></div>'
            return STYLE+skeleton
        transport=''.join(hidden(k,values.get(k,'')) for k in ('csrf','company','permintaan','revisi','fingerprint'))+hidden('aksi','simpan')
        alert='<div class="quote-alert" role="alert" tabindex="-1" id="quote-error" data-quote-error-field="'+text(error_field)+'">'+text(error)+'</div><script>document.getElementById("quote-error").focus()</script>' if error else ''
        controls=self.source_info(values)+'<div class="quote-fields">'+picker('pelanggan','Pelanggan','pelanggan',opts.get('pelanggan'),raw.get('pelanggan',''))
        controls+=isian_tanggal.field('tanggal','Tanggal transaksi',raw.get('tanggal',''),prefix='quote',help_id='quote-date-help')
        controls+=field('jatuh_tempo','Jatuh tempo (opsional)',tanggal_tampil(raw.get('jatuh_tempo')) if raw.get('jatuh_tempo') else '', 'maxlength="10" pattern="[0-9]{2}-[0-9]{2}-[0-9]{4}" placeholder="DD-MM-YYYY" aria-describedby="quote-date-help"')
        controls+=field('termin','Termin (opsional)',raw.get('termin',''),'maxlength="80"')+field('referensi','Referensi (opsional)',raw.get('referensi',''),'maxlength="160"')
        controls+='<div><label class="quote-check"><input type="checkbox" name="harga_termasuk_pajak" value="1"'+(' checked' if raw.get('harga_termasuk_pajak') else '')+'>Harga termasuk PPN</label></div></div><p id="quote-date-help" class="quote-note">Format tanggal: DD-MM-YYYY. Jatuh tempo boleh dikosongkan.</p>'
        rows=raw.get('item') or [dict(id=str(uuid4()),jumlah='',harga='',diskon='0',diskon_jenis='persen')]
        controls+='<h2>Rincian produk</h2><p class="quote-note">Jumlah maksimal enam desimal; harga dan diskon maksimal dua desimal. Gunakan titik untuk desimal, tanpa pemisah ribuan.</p><div data-quote-rows>'+''.join(item_editor(row,i,opts) for i,row in enumerate(rows))+'</div><button type="button" class="secondary" data-quote-add>+ Tambah produk</button>'
        controls+=textarea('pesan','Pesan (opsional)',raw.get('pesan',''),2000)
        controls+=self.status_controls(revisi,values)
        recovery=''
        if uncertain:
            recovery='<div class="quote-submitted" role="status"><h2>Periksa hasil penyimpanan</h2><p>Hasil belum pasti. Isian dan identitas permintaan dipertahankan. Periksa hasil sebelum mencoba lagi.</p><a href="'+self.base+'/status/'+text(values.get('permintaan',''))+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a></div>'
        form='<form method="post" action="'+self.base+'/simpan/'+text(ident)+'" data-quote-editor data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-company="'+text(values.get('company',''))+'">'+transport+recovery+'<fieldset'+(' disabled' if loading or uncertain else '')+'>'+controls+'<section class="quote-impact" data-quote-impact aria-live="polite">'+self.impact(snap)+self.copy('</section><div class="quote-actions"><button type="submit" data-quote-save>Simpan Penawaran</button><a href="')+text(cancel)+'" data-quote-cancel>Batal</a><span data-quote-state role="status"></span></div></fieldset></form>'
        if error and error_field:
            name=error_name(error_field)
            if name:
                pattern=r'<(?:input|select|textarea)\b[^>]*\bname="'+re.escape(text(name))+r'"[^>]*>'
                def mark(match):
                    tag=match.group(0)
                    if 'type="hidden"' in tag:return tag
                    if 'aria-describedby="' in tag:
                        tag=re.sub(r'aria-describedby="([^"]*)"',lambda m:'aria-describedby="'+m.group(1)+' quote-error"',tag)
                    else:tag=tag[:-1]+' aria-describedby="quote-error">'
                    return tag[:-1]+' aria-invalid="true" data-quote-invalid>'
                form=re.sub(pattern,mark,form,count=1)
        return STYLE+isian_tanggal.STYLE+'<div class="quote-ui"><section class="panel">'+alert+form+'</section></div>'+isian_tanggal.SCRIPT+self.script

    def detail(self, record, history, csrf, company):
        from . import daftar_transaksi_mobile as mobile
        ident=record['id'];s=record['snapshot'];raw=s['isian'];deleted=record['status']=='dihapus'
        body=('<p class="quote-note">Versi '+text(record['revisi'])+' · baca saja. <a href="'+self.base+'/'+text(ident)+'">Buka versi terbaru</a></p>'if record.get('historical')else'')
        body+='<h2>'+text(record['nomor'])+'</h2>'+sales.badge('Dihapus' if deleted else self.domain.STATES.get(record['status'],record['status']))
        body+=_meta([('Pelanggan',s['pelanggan']['nama']),('Organisasi',s['pelanggan'].get('organisasi') or '—'),('Tanggal transaksi',tanggal_tampil(raw['tanggal'])),('Jatuh tempo',tanggal_tampil(raw.get('jatuh_tempo'))),('Termin',raw.get('termin') or '—'),('Referensi',raw.get('referensi') or '—')])
        body+=_lines(s,self.label)+'<section class="quote-impact">'+self.impact(s)+'</section>'
        if raw.get('pesan'): body+=_meta([('Pesan',raw['pesan'])])
        if not deleted and not record.get('historical'):
            body+=self.copy('<section class="quote-evidence"><h3>Tindakan Penawaran</h3><div class="quote-actions"><a class="action" href="')+self.base+'/'+text(ident)+self.copy('/ubah">Ubah Penawaran</a><a class="quote-danger" href="')+self.base+'/'+text(ident)+self.copy('/hapus">Hapus Penawaran</a></div>')
            body+='<form method="post" action="'+self.base+'/'+text(ident)+'/status" class="quote-status-form" data-quote-mark>'+hidden('csrf',csrf)+hidden('company',company)+hidden('permintaan',str(uuid4()))+hidden('revisi',record['revisi'])+select('status',self.copy('Status Penawaran'),list(self.domain.STATES.items()),record['status'])+'<button type="submit" class="secondary">Simpan Status</button></form><p class="quote-note">Status dicatat secara manual; perubahan status tidak mengirim pesan, mengurangi stok, atau membentuk tagihan.</p></section>'
        columns=('Versi','Tindakan','Status','Oleh','Waktu')
        rows=''
        for h in history:
            cells=['<a href="'+self.base+'/'+text(ident)+'?versi='+text(h['revisi'])+'">Versi '+text(h['revisi'])+'</a>',text(('Ditandai terkirim' if h['aksi']=='status' and h['status']=='terkirim' else {'buat':'Dibuat','ubah':'Diubah','status':'Status diubah','hapus':'Dihapus'}.get(h['aksi'],h['aksi']))),text(self.domain.STATES.get(h['status'],'Dihapus' if h['status']=='dihapus' else h['status'])),text(h.get('pengguna_nama') or 'Pengguna perusahaan'),text(waktu_tampil(h.get('waktu')))]
            rows+=mobile.record_row(cells,labels=columns,row_key=self.base+':'+str(ident)+':versi:'+str(h['revisi']))
        body+='<details class="quote-evidence"><summary>Riwayat perubahan</summary>'+table(self.copy('Riwayat Penawaran'),columns,rows).replace('<table','<table data-record-list data-list-primary',1)+'</details>'
        return STYLE+mobile.STYLE+'<div class="quote-ui sales-document"><section class="panel">'+body+'</section></div>'+self.script+mobile.SCRIPT

    def confirm_delete(self, record, csrf, company, key):
        s=record['snapshot'];ident=record['id']
        body='<h2>Hapus '+text(record['nomor'])+self.copy('?</h2><p>Penawaran tidak akan muncul pada daftar aktif. Dokumen dan riwayat perubahan tetap tercatat.</p>')
        body+=_meta([('Pelanggan',s['pelanggan']['nama']),('Tanggal',tanggal_tampil(s['isian']['tanggal'])),(self.copy('Total Penawaran'),money(s['total_minor']))])
        body+='<p>Stok, HPP, piutang, kas/bank, dan jurnal tidak berubah.</p><form method="post" action="'+self.base+'/'+text(ident)+'/hapus" data-quote-delete>'+hidden('csrf',csrf)+hidden('company',company)+hidden('permintaan',key)+hidden('revisi',record['revisi'])+hidden('status','dihapus')+self.copy('<div class="quote-actions"><button type="submit" class="quote-delete">Hapus Penawaran</button><a href="')+self.base+'/'+text(ident)+'">Batal</a></div></form>'
        return STYLE+'<div class="quote-ui"><section class="panel">'+body+'</section></div>'+self.script

    def header(self, *, action=None):
        return STYLE+sales.header(self.group,action=action)

    def listing_note(self):
        return 'Penawaran adalah penawaran harga kepada pelanggan. Tidak ada perubahan stok, piutang, atau jurnal.'

    def listing(self, records, page, more, query='', status=''):
        from .list_paging import controls
        from . import daftar_transaksi_mobile as mobile
        filters=('<form method="get" action="'+self.base+self.copy('" class="quote-fields" aria-label="Filter Penawaran">')
            +field('q','Cari nomor, pelanggan, atau referensi',query,'maxlength="160" type="search"')
            +select('status','Status',[('',self.copy('Semua penawaran aktif')),*self.domain.STATES.items(),('dihapus','Dihapus')],status)
            +'<div class="quote-actions"><button type="submit">Tampilkan</button></div></form>')
        rows='';previous=None
        for record in records:
            snap=record['snapshot'];raw=snap['isian']
            label='Dihapus'if record['status']=='dihapus'else self.domain.STATES.get(record['status'],record['status'])
            cells=['<a href="'+self.base+'/'+text(record['id'])+'">'+text(record['nomor'])+'</a>',text(snap['pelanggan']['nama']),(text(tanggal_tampil(raw['tanggal'])),{'class':'quote-nowrap'}),(text(tanggal_tampil(raw.get('jatuh_tempo'))),{'class':'quote-nowrap'}),sales.badge(label),(money(snap['total_minor']),{'class':'quote-nowrap'})]
            key,month_label=mobile.month(raw['tanggal'])
            if key!=previous:rows+=mobile.heading(raw['tanggal'],6)
            previous=key
            rows+=mobile.row(cells,day=raw['tanggal'],url=self.base+'/'+str(record['id']),number=record['nomor'],party=snap['pelanggan']['nama'],amount=money(snap['total_minor']),status=label,status_kind='danger'if record['status']=='dihapus'else'neutral',balance='Jatuh tempo '+tanggal_tampil(raw.get('jatuh_tempo')))
        if not rows:
            empty=self.copy('Tidak ada Penawaran yang sesuai dengan pencarian atau status ini.') if query or status else self.copy('Belum ada Penawaran. Pilih Tambah Penawaran untuk membuat penawaran pertama.')
            rows='<tr><td colspan="6">'+text(empty)+'</td></tr>'
        listing_table=table(self.copy('Penawaran'),('Nomor','Pelanggan','Tanggal','Jatuh tempo','Status','Jumlah'),rows).replace('<table','<table data-transaction-list data-list-primary',1)
        return STYLE+mobile.STYLE+'<div class="quote-ui"><section class="panel">'+filters+'<p class="quote-note">'+text(self.listing_note())+'</p><div class="quote-list" data-transaction-container>'+listing_table+'</div>'+controls(self.base,page,more,dict(q=query,status=status),count=len(records))+'</section></div>'+mobile.SCRIPT
