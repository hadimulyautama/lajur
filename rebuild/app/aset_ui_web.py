"""Shared asset presentation; no posting, policy defaults or mutable state."""
from datetime import date,datetime
from html import escape
import re
from uuid import UUID
import psycopg
from fastapi import HTTPException
from . import web
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
from .kas_bank import rupiah as money
from .list_paging import size as list_size,offset,controls,page as list_page
from . import daftar_transaksi_mobile as mobile

STYLE='''<style>.asset-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:16px}.asset-facts dt{font-size:13px;color:var(--muted,#53675c)}.asset-facts dd{margin:6px 0;overflow-wrap:anywhere}.asset-card{padding:16px 0;border-bottom:1px solid var(--line,#d5dfd8)}.asset-states{display:flex;flex-wrap:wrap;gap:12px}.asset-states span{padding:4px 8px;background:var(--soft,#edf3ed);border-radius:6px}.asset-note{padding:14px;border:1px solid var(--line,#d5dfd8);border-radius:10px;background:var(--surface,#fff)}.asset-form{max-width:760px}.asset-history{overflow-wrap:anywhere}html[data-theme=dark] main .asset-form [data-asset-stop]{background:var(--surface)!important;color:var(--alert)!important;border-color:var(--alert)!important}.asset-form input[type=radio],.asset-form input[type=checkbox]{width:auto;min-height:20px}.asset-form fieldset{min-width:0}.asset-form label.asset-choice{display:flex;align-items:center;gap:12px;min-height:44px;margin:0;cursor:pointer}.asset-form .asset-choice input[type=radio]{flex:none;width:20px;height:20px;min-height:0;margin:0;padding:0}.asset-wide{grid-column:1/-1}.asset-more{margin:4px 0 12px}.asset-more summary{display:list-item;padding:10px 0;min-height:44px;box-sizing:border-box;cursor:pointer;color:var(--muted,#53675c)}.asset-more p{margin:0 0 12px}.asset-source a,.asset-wide dd>a{display:inline-flex;align-items:center;min-height:44px;margin-left:4px}.asset-wide dd>a{margin-left:0}.asset-context{display:flex;flex-wrap:wrap;gap:4px 12px;margin:0 0 16px;overflow-wrap:anywhere}.asset-context span{color:var(--muted,#53675c)}.asset-pending{padding-left:22px;overflow-wrap:anywhere}.asset-pending li{margin:0 0 8px}.asset-pending a{display:inline-flex;align-items:center;min-height:44px}.asset-values dd{font-weight:600;font-variant-numeric:tabular-nums}.asset-form .actions,.asset-facts~.actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.asset-facts~.actions>a,.asset-facts~.actions>button{display:inline-flex;align-items:center;min-height:44px}.asset-readonly{white-space:normal;overflow-wrap:anywhere;margin:6px 0 16px;padding:12px;border:1px solid var(--line,#d5dfd8);border-radius:8px}.asset-field-label{font-weight:600}.asset-form [data-activation-preview-button]{background:var(--surface,#fff);color:var(--ink,#243e30);border:1px solid var(--line,#d5dfd8)}.asset-form [data-asset-stop]{background:var(--surface,#fff);color:var(--alert,#79311c);border:1px solid currentColor}.asset-form [role=alert]{background:var(--alert-bg,#fff1e8);color:var(--alert,#79311c);padding:12px;border:1px solid currentColor;border-radius:8px;overflow-wrap:anywhere}.asset-history ol{padding-left:22px}.asset-ref{overflow-wrap:anywhere;font-size:13px}.asset-journal{font-variant-numeric:tabular-nums}@media(max-width:760px){.asset-facts{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.asset-values{grid-template-columns:minmax(0,1fr);gap:0}.asset-values>div{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:0 12px;padding:8px 0;border-bottom:1px solid var(--line,#d5dfd8)}.asset-values dd{margin:0}.asset-form .actions>*{flex:1;min-width:140px}.asset-form input,.asset-form select,.asset-form textarea{font-size:16px}.asset-facts~.actions{align-items:stretch}.asset-facts~.actions>a{overflow-wrap:anywhere;max-width:100%}}</style>'''+mobile.STYLE


def day(value):
    if value is None or value=='':return 'Belum dicatat'
    if isinstance(value,datetime):return waktu_tampil(value)
    if isinstance(value,str):
        try:
            if 'T'in value:value=datetime.fromisoformat(value)
            elif len(value)==10:value=date.fromisoformat(value)
        except ValueError:pass
    return waktu_tampil(value)if isinstance(value,datetime)else tanggal_tampil(value)


MODES={'belum_ditentukan':'Penyusutan belum ditentukan','dengan':'Dengan Penyusutan','tanpa':'Tanpa Penyusutan'}


def asset_identity(number,name,mode=None):
    """Read-only name and number, so a page opened directly still says whose it is."""
    return '<p class="asset-context" data-asset-context><strong>'+escape(name)+'</strong><span>'+escape(number)+'</span>'+('<span>'+escape(MODES[mode])+'</span>'if mode in MODES else'')+'</p>'


def asset_context(c,asset):
    row=c.execute('SELECT nomor,nama FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()
    return asset_identity(*row)if row else''


def retained_context(active,asset):
    """For a form about to be saved: context only, never a reason to reject it."""
    try:
        with web._principal(active,read_snapshot=True)as c:return asset_context(c,asset)
    except(psycopg.Error,HTTPException):return''


def recovery(url):
    return '<p role="status">Hasil simpan belum dapat dipastikan. Periksa hasil sebelum mengubah isian atau meninggalkan halaman.</p><p data-engine-recovery><a data-nav-outcome href="'+escape(url,quote=True)+'">Periksa hasil permintaan</a></p>'


def form_open(action,uncertain=False):
    return '<form method="post" action="'+escape(action,quote=True)+'"'+(' data-uncertain="1"'if uncertain else'')+'>'


def submitted(data,request,active):
    """Reflect bounded raw fields only after authenticating the original envelope."""
    pairs=list(data.multi_items())
    if len(pairs)>40 or len({k for k,v in pairs})!=len(pairs)or any(type(v)is not str or len(v)>2000 for k,v in pairs):
        raise HTTPException(422,'Isian formulir tidak sesuai.')
    v=dict(pairs)
    try:company=UUID(v['company']);UUID(v['permintaan'])
    except(KeyError,ValueError,TypeError):raise HTTPException(422,'Identitas formulir tidak sesuai. Buka kembali formulir.')from None
    web._check_company(active,company);web._csrf(request,active,v.get('csrf',''))
    return v


def listing(path,headers,rows,*,number,more,count,loading=False):
    """One bounded table for desktop and native whole-card links on mobile."""
    body='<div class="table-wrap" data-transaction-container><table data-transaction-list data-list-primary><thead><tr>'+''.join('<th>'+escape(x)+'</th>'for x in headers)+'</tr></thead><tbody>'
    body+=''.join(rows)if rows else'<tr><td colspan="'+str(len(headers))+'">'+('Memuat daftar…'if loading else'Belum ada data yang cocok.')+'</td></tr>'
    return body+'</tbody></table></div>'+controls(path,number,more,count=count,loading=loading)+mobile.SCRIPT


def journal_table(rows,*,caption='Rincian jurnal',key='journal'):
    """One escaped journal, three desktop columns and labeled mobile records."""
    body='<div class="table-wrap"><table data-record-list data-list-primary class="asset-journal"><caption>'+escape(caption)+'</caption><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>'
    for ordinal,(account,debit,credit)in enumerate(rows):
        body+=mobile.record_row([escape(str(account)),money(debit),money(credit)],labels=('Akun','Debit','Kredit'),row_key=str(key)+':'+str(ordinal))
    return body+'</tbody></table></div>'+mobile.SCRIPT


def history(values):
    """Readable audit facts; production does not show minor units as rupiah."""
    names={'tanggal':'Tanggal','tanggal_mulai':'Mulai buku','tanggal_penguasaan':'Tanggal penguasaan','tanggal_serah_terima':'Serah terima','tanggal_diterima':'Bukti diterima','efektif':'Efektif','mulai':'Mulai buku','metode':'Metode','umur_bulan':'Umur manfaat (bulan)','residu':'Nilai residu'if formal()else'Residu (minor)','referensi':'Referensi','referensi_review':'Referensi peninjauan','alasan':'Alasan','penguasaan':'Penguasaan','kebijakan':'Pilihan aturan','prorata':'Konvensi periode'}
    readable={'garis_lurus':'Garis lurus','bulan_penuh':'Jumlah penuh bulanan','batas_jadwal':'Batas jadwal','buku_eksplisit':'Konfigurasi buku per aset','penghentian_permanen':'Penghentian permanen','balik_penuh':'Pembalik penuh','ditinjau':'Ditinjau pengguna'}
    body='';technical=''
    for key,value in values.items():
        label=names.get(key,key.replace('_',' ').capitalize())
        if formal()and key in('pengakuan_id','fingerprint','digest'):
            technical+='<dt>'+escape(label)+'</dt><dd class="asset-ref">'+escape(str(value))+'</dd>';continue
        display=day(value)if key in('tanggal','tanggal_mulai','tanggal_penguasaan','tanggal_serah_terima','tanggal_diterima','efektif','mulai')else str(value)
        if formal():
            if key=='residu':
                try:display=money(int(value))
                except(ValueError,TypeError):display='Nilai belum terverifikasi'
            else:display=readable.get(display,display)
        body+='<dt>'+escape(label)+'</dt><dd>'+escape(display)+'</dd>'
    return '<dl>'+body+'</dl>'+('<details><summary>Rujukan teknis sumber</summary><dl>'+technical+'</dl></details>'if technical else'')


def protect(body,uncertain):
    if not uncertain:return body
    body=body.replace('<form method="post"','<form data-uncertain="1" method="post"')
    # Only generated, escaped outcome links; existing values are never changed.
    return re.sub(r'<a href="([^"<>]*/status/[^"<>]+)">([^<>]*)</a>',
        lambda m:'<span data-engine-recovery><a data-nav-outcome href="'+m[1]+'">'+m[2]+'</a></span>',body)


def lookup_choices(c,kind,*,q='',number=1,selected='',available=False):
    if kind not in ('aset','pemasok')or len(q)>160 or not 1<=number<=10000:raise HTTPException(422,'Pencarian pilihan tidak sesuai.')
    if kind=='aset':
        where="NOT EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id))"if available else'true'
        sql="SELECT a.id,a.nomor||' · '||a.nama FROM lajur.aset_register a WHERE "+where+" AND strpos(lower(a.nomor||' '||a.nama),lower(%s))>0 ORDER BY lower(a.nama),a.id LIMIT 21 OFFSET %s"
        selected_sql="SELECT a.id,a.nomor||' · '||a.nama FROM lajur.aset_register a WHERE "+where+" AND a.id=%s"
    else:
        sql="SELECT id,nama FROM lajur.kontak WHERE aktif AND 'pemasok'=ANY(tipe)AND strpos(lower(nama),lower(%s))>0 ORDER BY lower(nama),id LIMIT 21 OFFSET %s"
        selected_sql="SELECT id,nama FROM lajur.kontak WHERE aktif AND 'pemasok'=ANY(tipe)AND id=%s"
    rows=c.execute(sql,(q,(number-1)*20)).fetchall();items=[dict(value=str(i),label=n)for i,n in rows[:20]]
    if selected:
        try:ident=UUID(str(selected))
        except ValueError:raise HTTPException(422,'Pilihan tidak sesuai.')from None
        if not any(x['value']==str(ident)for x in items):
            found=c.execute(selected_sql,(ident,)).fetchone()
            if found:items.insert(0,dict(value=str(found[0]),label=found[1]))
    return dict(items=items,more=len(rows)>20,page=number)


def lookup(name,label,items,selected='',*,available=False):
    body='<div data-asset-lookup data-kind="'+name+'" data-available="'+('1'if available else'0')+'"><label>Cari '+label.lower()+'<input type="search" maxlength="160" data-lookup-query autocomplete="off" placeholder="Ketik nama atau nomor"></label><label>'+label+'<select name="'+name+'" required><option value="">Pilih '+label.lower()+'</option>'
    for item in items:body+='<option value="'+escape(item['value'],quote=True)+'"'+(' selected'if item['value']==str(selected)else'')+'>'+escape(item['label'])+'</option>'
    return body+'</select></label><div class="actions"><button type="button" data-lookup-prev disabled>Sebelumnya</button><button type="button" data-lookup-next>Berikutnya</button></div><p role="status" data-lookup-status>20 pilihan per muat. Cari untuk menemukan pilihan lain.</p><noscript><p>Pencarian pilihan memerlukan JavaScript. Isian yang telah dipilih tetap dapat disimpan; gunakan pencarian server di atas sebelum mengisi rincian.</p></noscript></div>'


LOOKUP_SCRIPT=r'''<script>(()=>{for(const box of document.querySelectorAll('[data-asset-lookup]')){
 const input=box.querySelector('[data-lookup-query]'),select=box.querySelector('select'),prev=box.querySelector('[data-lookup-prev]'),next=box.querySelector('[data-lookup-next]'),status=box.querySelector('[data-lookup-status]'),retry=document.createElement('button');retry.type='button';retry.textContent='Coba pencarian lagi';retry.hidden=true;next.parentElement.append(retry);let failedTarget=1;let page=1,generation=0,controller=null,timer=null;
 async function load(target,external=false){clearTimeout(timer);controller?.abort();controller=new AbortController();const token=++generation,url=new URL('/pembelian-aset/pilihan',location.href);url.search=new URLSearchParams({jenis:box.dataset.kind,q:input.value,page:String(target),tersedia:box.dataset.available});if(box.dataset.document)url.searchParams.set('dokumen',box.dataset.document);status.textContent='Mencari…';retry.hidden=true;prev.disabled=next.disabled=true;
  try{const response=await fetch(url,{credentials:'same-origin',cache:'no-store',signal:controller.signal,headers:{Accept:'application/json'}});if(!response.ok)throw Object.assign(Error('search'),{status:response.status});const data=await response.json();if(token!==generation)return;if(!Array.isArray(data.items)||data.items.length>20)throw Error('shape');const current=select.selectedOptions[0]?.cloneNode(true),value=select.value;const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Pilih';select.replaceChildren(placeholder);for(const item of data.items){if(typeof item.value!=='string'||typeof item.label!=='string')throw Error('shape');const option=document.createElement('option');option.value=item.value;option.textContent=item.label;select.append(option);}if(value&&!data.items.some(x=>x.value===value)&&current)select.prepend(current);select.value=value;page=target;prev.disabled=page===1;next.disabled=!data.more;status.textContent='Pilihan halaman '+page+'. Pilihan sebelumnya tetap sampai diganti.';return data;
  }catch(error){if(token===generation&&!controller.signal.aborted){status.textContent='Pilihan belum dapat dimuat. Pilihan lama tetap. Coba pencarian yang sama lagi.';prev.disabled=next.disabled=true;failedTarget=target;retry.hidden=false;}if(external)throw error;}
 }
 box.lajurChoicePort={
  load:async(q,number,signal)=>{if(signal.aborted)throw new DOMException('Cancelled','AbortError');input.value=q;const stop=()=>{++generation;controller?.abort();};signal.addEventListener('abort',stop,{once:true});try{const data=await load(number,true);if(!data)throw new DOMException('Cancelled','AbortError');return data;}finally{signal.removeEventListener('abort',stop);}},
  selected:()=>select.value?{value:select.value,label:select.selectedOptions[0]?.textContent||select.value}:null,
  commit:item=>{if(item&&! [...select.options].some(x=>x.value===item.value))select.append(new Option(item.label,item.value));select.value=item?.value||'';},
  context:()=>[box.dataset.available,box.dataset.document].join('|')
 };box.dataset.lajurChoiceReady='1';
 retry.addEventListener('click',()=>load(failedTarget));input.addEventListener('input',()=>{clearTimeout(timer);controller?.abort();generation++;timer=setTimeout(()=>load(1),250)});prev.addEventListener('click',()=>load(page-1));next.addEventListener('click',()=>load(page+1));select.addEventListener('change',()=>{controller?.abort();generation++});addEventListener('pagehide',()=>{clearTimeout(timer);controller?.abort()});
}})();</script>'''

# Set only by an authenticated route AFTER its full readiness check. A configured
# flag, a saved plan, and fixture switches are not proof of release63 readiness.
from contextvars import ContextVar
_formal_verified=ContextVar('aset_ui_formal63_verified',default=False)

def reset_formal():_formal_verified.set(False)

def bind_verified(c):
    from . import aset_adapter62,aset_startup63
    if aset_adapter62.formal(c):
        if not aset_startup63.installed(c):raise HTTPException(503,'Otomasi Aset Tetap belum terpasang lengkap. Tidak ada perubahan disimpan.')
        _formal_verified.set(True)
    else:_formal_verified.set(False)

def formal():return _formal_verified.get()


def automation_panel(state):
    """Present only validated status DTOs; never infer activation from a plan."""
    body='<section class="panel"><h2>Otomasi penyusutan</h2><p><strong>'+escape(state['label'])+'</strong></p>'
    if state.get('keterangan'):body+='<p role="status">'+escape(state['keterangan'])+'</p>'
    body+='<dl class="asset-facts"><div><dt>Pelaksana</dt><dd>'+escape(state.get('pelaksana','Sistem perusahaan'))+'</dd></div>'
    next_day=state.get('tanggal_periode_tertahan')or state.get('tanggal_berikutnya')
    label='Tanggal yang tertahan'if state['status']in('tertahan','perlu_koreksi')else'Tanggal buku berikutnya'
    body+='<div><dt>'+label+'</dt><dd>'+escape(day(next_day)if next_day else'Belum tersedia')+'</dd></div>'
    if state.get('penghentian'):body+='<div><dt>Penghentian efektif</dt><dd>'+escape(day(state['penghentian']))+'</dd></div>'
    if state.get('versi')is not None:body+='<div><dt>Versi jadwal</dt><dd>'+str(state['versi'])+'</dd></div>'
    body+='</dl>'
    worker=state.get('worker')or{}
    body+='<details><summary>Pelaksanaan Sistem</summary><p>'+escape(worker.get('label','Laporan Sistem belum tersedia'))+'</p>'
    if worker.get('diperiksa_pada'):body+='<p>Dicatat '+escape(day(worker['diperiksa_pada']))+'. Laporan terakhir ini tidak memastikan Sistem masih sehat saat ini.</p>'
    if worker.get('alasan'):body+='<p>Alasan laporan: '+escape(worker['alasan'])+'</p>'
    return body+'</details></section>'


def schedule_panel(state,book,mode):
    """Say which schedule applies before describing it: none, components, or the asset's own."""
    from . import aset_projection110 as projection
    if mode=='tanpa'and state['status']=='belum_aktif':
        return '<section class="panel"><h2>Otomasi penyusutan</h2><p><strong>Tidak berlaku — Tanpa Penyusutan</strong></p><p>Sistem perusahaan tidak menjadwalkan atau membukukan penyusutan untuk aset ini.</p></section>'+components_panel(book,mode)
    if not projection.by_component(book):return automation_panel(state)
    body='<section class="panel"><h2>Otomasi penyusutan</h2><p><strong>Jadwal per komponen</strong></p><p>Setiap komponen mempunyai jadwal sendiri. Jadwal tingkat aset tidak dipakai lagi sejak aset ini disesuaikan.</p></section>'+components_panel(book,mode)
    if state.get('jadwal_id'):
        body+='<details class="asset-more"><summary>Jadwal tingkat aset sebelum penyesuaian</summary><p>Hanya berlaku untuk periode sebelum diambil alih jadwal komponen.</p>'+automation_panel(state)+'</details>'
    return body


def components_panel(book,mode):
    from . import aset_projection110 as projection
    if not projection.by_component(book):return ''
    scheduled=mode=='dengan';labels=('Komponen','Perolehan','Akumulasi','Nilai buku')+(('Status','Mulai','Tanggal buku berikutnya')if scheduled else())
    body='<section class="panel"><h2>Komponen aset</h2><div class="table-wrap"><table data-record-list><thead><tr>'+''.join('<th>'+x+'</th>'for x in labels)+'</tr></thead><tbody>'
    for ordinal,c in enumerate(book['components']):
        # A component that was never split off is the asset itself.
        cells=[escape('Seluruh aset'if len(book['components'])==1 else c['name']),money(c['cost']),money(c['accumulated']),money(c['cost']-c['accumulated'])]
        if scheduled:
            status=projection.component_state(c);due=c['next']if status=='Terjadwal'else None
            cells+=[status+(' '+escape(day(c['stop']))if c['stop']else''),escape(day(c['start']))if c['start']else'Belum ditetapkan',escape(day(due))if due else'Tidak ada']
        body+=mobile.record_row(cells,labels=labels,row_key='komponen:'+str(ordinal))
    pending=''if book['book_verified']else'<p>Nilai komponen belum mencakup sumber perbaikan yang menunggu rekonsiliasi.</p>'
    return body+'</tbody></table></div>'+pending+'</section>'+mobile.SCRIPT


def content_navigation(body):
    """The sidebar owns global list navigation; retain contextual object links."""
    if not formal():return body
    body=re.sub(r'<a href="/(?:aset-tetap|pembelian-aset|penawaran-aset)">[^<>]*</a>','',body)
    body=re.sub(r'<p>\s*·\s*','<p>',body)
    body=re.sub(r'\s*·\s*</p>','</p>',body)
    return re.sub(r'<p>\s*</p>','',body)
