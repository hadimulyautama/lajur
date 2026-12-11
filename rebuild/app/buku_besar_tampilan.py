"""Compact/expanded ledger controls and exact server-rendered balances."""
from html import escape
import hashlib,json
from urllib.parse import urlencode
from . import buku_besar as domain,isian_tanggal,daftar_transaksi_mobile as mobile
from .kas_bank import rupiah
from .list_paging import controls,SIZES
from .tampilan_tanggal import tanggal_tampil
BASE='/buku-besar'
def e(v):return escape(str(v),quote=True)
def anchor(code):return 'ledger-'+code.encode('utf-8').hex()
def balance(v):return rupiah(abs(v))+(' D' if v>0 else ' K' if v<0 else '')
def query(selected,company,**updates):
    values=dict(awal=selected.period.start.isoformat(),akhir=selected.period.end.isoformat(),company=str(company),mode=selected.mode,akun=selected.account,kosong='1' if selected.show_empty else '0',halaman=selected.page,per_page=selected.page_size,baris_per_page=selected.line_size)
    if selected.detail:values.update(rincian=selected.detail,baris=selected.line_page)
    for k,v in updates.items():
        if v is None:values.pop(k,None)
        else:values[k]=v
    return BASE+'?'+urlencode(values)

STYLE='''<style>
.ledger-filter{min-width:0}.ledger-filter .form-grid{align-items:end}.ledger-filter input{min-width:0}
.ledger-filter .ledger-switch{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px;align-items:center}.ledger-switch button{min-height:44px}.ledger-switch .secondary{background:#edf3ee;color:#23503d;border:1px solid #a4bcac}.ledger-switch button[aria-pressed=true]{background:#23503d;color:white;box-shadow:inset 0 0 0 2px #143c2b}
.ledger-filter .ledger-zero{display:flex;align-items:flex-start;gap:10px;margin-top:16px}.ledger-filter .ledger-zero{min-height:44px}.ledger-zero input{width:22px;height:22px;min-height:22px;margin:0;flex:none}
.ledger-note{font-size:13px;color:var(--muted,#53665b)}.ledger-error{padding:14px;border-left:4px solid #9f3529;background:#fff0ed;color:#792317}
.ledger-report{min-width:0}.ledger-report table{width:100%;border-collapse:collapse}.ledger-compact{min-width:600px;table-layout:fixed}.ledger-compact th:first-child{width:44%}.ledger-money{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.ledger-report caption{text-align:left;color:var(--muted,#53665b);font-size:13px;padding:0 0 12px}.ledger-report th,.ledger-report td{vertical-align:top}.ledger-code{display:block;font-size:12px;color:var(--muted,#607167);margin-top:5px;overflow-wrap:anywhere}.ledger-toggle{display:inline-block;min-height:44px;font-weight:650;overflow-wrap:anywhere}.ledger-toggle:focus-visible,.ledger-pager a:focus-visible{outline:3px solid #28754e;outline-offset:3px}
.ledger-detail-row[hidden]{display:none}.ledger-detail-row>td{padding:0!important}.ledger-inline{contain:inline-size;min-width:0;max-width:100%;padding:18px 12px;background:#f7faf7}.ledger-inline .panel{margin:0;padding:0;border:0;background:transparent}
.ledger-detail{min-width:0;margin-top:18px}.ledger-detail h2,.ledger-detail h3{overflow-wrap:anywhere}.ledger-detail table{min-width:1160px}.ledger-detail td:nth-child(1){white-space:nowrap}.ledger-detail td:nth-child(2){min-width:150px}.ledger-detail td:nth-child(3){min-width:230px;max-width:380px;overflow-wrap:anywhere}.ledger-detail td:nth-child(4){min-width:140px;max-width:240px;overflow-wrap:anywhere}.ledger-detail td:nth-child(5){min-width:150px;overflow-wrap:anywhere}
.ledger-balances{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.ledger-balances div{min-width:0}.ledger-balances dt{font-size:13px;color:var(--muted,#53665b)}.ledger-balances dd{margin:7px 0 12px;font-size:18px;font-weight:700;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}.ledger-pager{display:flex;gap:18px;align-items:center;flex-wrap:wrap;margin:18px 0}.ledger-pager a{min-height:44px;display:inline-flex;align-items:center}.ledger-report tfoot td,.ledger-report tfoot th{font-weight:700;border-top:2px solid #93ac9b}
@media(max-width:760px){.ledger-filter .form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.ledger-filter .wide{grid-column:1/-1}.ledger-balances{grid-template-columns:minmax(0,1fr);gap:0}.ledger-inline{width:calc(100vw - 76px);max-width:calc(100vw - 76px);padding:16px 4px}.ledger-detail{padding:0}.ledger-switch button{flex:1}.ledger-filter .ledger-submit{width:100%}}
@media(max-width:760px){
.ledger-report .ledger-compact{display:block;min-width:0;width:100%;table-layout:auto}
.ledger-compact>thead{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip-path:inset(50%)}
.ledger-compact>tbody{display:block}.ledger-compact>tbody>tr:not(.ledger-detail-row){display:grid;grid-template-columns:minmax(0,1fr);gap:8px;padding:14px;border:1px solid var(--line,#d4dfd7);border-radius:10px;margin:10px 0}
.ledger-compact>tbody>tr:not(.ledger-detail-row)>:is(th,td){display:block;width:auto;text-align:left;border:0;padding:0;min-width:0;white-space:normal}
.ledger-compact>tbody>tr:not(.ledger-detail-row)>td::before{content:attr(data-label);display:block;font-size:12px;color:var(--muted,#53665b);font-weight:600}
.ledger-compact .ledger-detail-row:not([hidden]),.ledger-compact .ledger-detail-row>td{display:block;width:100%}
.ledger-detail table[data-record-list]>tfoot,.ledger-detail table[data-record-list]>tfoot>tr{display:block}.ledger-detail table[data-record-list]>tfoot>tr>:is(th,td){display:block;max-width:100%;white-space:normal;text-align:left}.ledger-detail table[data-record-list]>tfoot td[data-summary-label]::before{content:attr(data-summary-label);display:block;font-size:12px;color:var(--muted,#53665b)}.ledger-compact>tfoot>tr>td::before{content:attr(data-label);display:block;font-size:12px;color:var(--muted,#53665b)}.ledger-compact>tfoot,.ledger-compact>tfoot>tr{display:block}.ledger-compact>tfoot>tr>:is(th,td){display:block;text-align:left;width:auto;white-space:normal}
}
@media screen and (max-width:760px){.ledger-report .ledger-compact>caption{display:block;width:100%;box-sizing:border-box;max-width:100%;text-align:left;white-space:normal}}
.ledger-line-more{display:none}@media(max-width:760px){[data-ledger-line-ready] nav{display:none}.ledger-line-more{display:inline-flex}}
@media(max-width:480px){.ledger-filter .form-grid{grid-template-columns:minmax(0,1fr)}}
</style>'''

def filters(values,selected,company,errors=None):
    errors=errors or {};mode=selected.mode if selected else values.get('mode','compact');mode=mode if mode in ('compact','expanded') else 'compact'
    body=STYLE+isian_tanggal.STYLE+'<section class="panel ledger-filter" aria-label="Filter Buku Besar">'
    if errors:body+='<div class="ledger-error" role="alert" tabindex="-1" id="ledger-filter-error">'+e(next(iter(errors.values())))+'</div>'
    body+='<form method="get" action="'+BASE+'" data-ledger-filter><input type="hidden" name="company" value="'+e(company)+'"><input type="hidden" name="per_page" value="'+str(selected.page_size if selected else (values.get('per_page') or domain.preferred_size()))+'"><input type="hidden" name="baris_per_page" value="'+str(selected.line_size if selected else (values.get('baris_per_page') or domain.preferred_size()))+'"><div class="form-grid">'
    for key,label in [('awal','Tanggal awal'),('akhir','Tanggal akhir')]:body+=isian_tanggal.field(key,label,values.get(key,''),prefix='ledger',help_id='ledger-date-help',error=errors.get(key))
    body+='<div class="wide"><label for="ledger-account">Akun</label><input id="ledger-account" name="akun" value="'+e(values.get('akun',''))+'" list="ledger-accounts" maxlength="100" autocomplete="off" placeholder="Semua akun" data-ledger-account aria-describedby="ledger-account-help"'+(' aria-invalid="true"' if 'akun' in errors else '')+'><small class="ledger-note" id="ledger-account-help">Kosongkan untuk semua akun. Cari nama atau pilih kode akun; akun nonaktif tetap dapat dilaporkan.</small><span class="ledger-note" data-ledger-account-state role="status"></span></div></div>'
    body+='<label class="ledger-zero"><input type="checkbox" name="kosong" value="1"'+(' checked' if values.get('kosong')=='1' else '')+'>Tampilkan juga akun tanpa saldo dan aktivitas</label><p class="ledger-note" id="ledger-date-help">DD-MM-YYYY. Kedua tanggal termasuk periode laporan.</p><div class="ledger-switch"><button class="ledger-submit" name="mode" value="'+mode+'">Tampilkan</button>'
    for name,label in [('compact','Compact'),('expanded','Expanded')]:body+='<button class="secondary" name="mode" value="'+name+'" aria-pressed="'+str(mode==name).lower()+'">'+label+'</button>'
    return body+'</div></form></section>'+isian_tanggal.SCRIPT

def options(rows):
    return '<datalist id="ledger-accounts">'+''.join('<option value="'+e(c)+'">'+e(c+' · '+n+(' (nonaktif)' if not active else ''))+'</option>' for c,n,active in rows)+'</datalist>'

def error(message):return '<div class="ledger-error" role="alert">'+e(message)+'</div>'

def detail(value,selected,company):
    a=value.account;ident=anchor(a.code);body=mobile.STYLE+'<section class="ledger-detail" data-ledger-detail data-company="'+e(company)+'" data-account="'+e(a.code)+'" data-start="'+selected.period.start.isoformat()+'" data-end="'+selected.period.end.isoformat()+'" data-page="'+str(value.page)+'" data-line-size="'+str(value.limit)+'" data-mode="'+selected.mode+'" data-filter-account="'+e(selected.account)+'" data-fingerprint="'+hashlib.sha256(json.dumps([a.code,a.opening,a.debit,a.credit,a.lines]).encode()).hexdigest()+'" aria-labelledby="'+ident+'-title">'
    body+='<h3 id="'+ident+'-title" tabindex="-1">'+e(a.name)+' <span class="ledger-code">'+e(a.code)+(' · Nonaktif' if not a.active else '')+'</span></h3><p class="ledger-note">'+tanggal_tampil(selected.period.start)+' s.d. '+tanggal_tampil(selected.period.end)+' · D = saldo debit, K = saldo kredit.</p><dl class="ledger-balances">'
    body+=''.join('<div><dt>'+label+'</dt><dd>'+formatted+'</dd></div>' for label,formatted in [('Saldo Awal',balance(a.opening)),('Mutasi debit periode',rupiah(a.debit)),('Mutasi kredit periode',rupiah(a.credit)),('Saldo Akhir',balance(a.closing))])+'</dl>'
    if value.page>1:body+='<p><strong>Saldo dibawa dari halaman sebelumnya: '+balance(value.carry)+'</strong></p>'
    if not value.rows:body+='<p class="empty" role="status">Tidak ada mutasi pada rentang ini.</p>'
    first=value.rows[0].number if value.rows else 0;last=value.rows[-1].number if value.rows else 0
    body+='<p class="ledger-note" data-ledger-range data-first="'+str(first)+'" data-last="'+str(last)+'" data-total="'+str(a.lines)+'">Transaksi '+str(first)+'–'+str(last)+' dari '+str(a.lines)+'. Satu baris mengikuti baris jurnal asal.</p><div class="table-wrap" role="region" tabindex="0" aria-label="Mutasi akun '+e(a.code)+'"><table data-record-list><caption>Nilai rupiah (Rp) · '+tanggal_tampil(selected.period.start)+' s.d. '+tanggal_tampil(selected.period.end)+'</caption><thead><tr>'+''.join('<th scope="col">'+h+'</th>' for h in ['Tanggal','Sumber','Deskripsi','Referensi','Nomor','Debit','Kredit','Saldo Berjalan'])+'</tr></thead><tbody>'
    for r in value.rows:
        meta=r.identity;source=meta.get('sumber');source_text=('<a href="'+e(source[1])+'">'+e(source[0])+'</a>') if source else e(meta.get('label_sumber_jurnal','Jurnal'))
        number=meta.get('nomor') or 'Nomor belum tersedia';number='<a href="/jurnal/'+str(r.journal)+'">'+e(number)+'</a>'
        if meta.get('nomor_jurnal') and meta['nomor_jurnal']!=meta.get('nomor'):number+='<span class="ledger-code">Jurnal '+e(meta['nomor_jurnal'])+'</span>'
        if meta.get('aksi')=='balik':number+='<span class="ledger-code">Pembalik</span>'
        if meta.get('nomor_versi') and meta['nomor_versi']!=meta.get('nomor'):number+='<span class="ledger-code">Versi '+e(meta['nomor_versi'])+'</span>'
        cells=[tanggal_tampil(r.day),source_text,e(r.description or '—'),e(meta.get('referensi_sumber')or'—'),number,
            (rupiah(r.debit),{'class':'ledger-money'}),(rupiah(r.credit),{'class':'ledger-money'}),(balance(a.opening+r.delta),{'class':'ledger-money'})]
        record=mobile.record_row(cells,labels=('Tanggal','Sumber','Deskripsi','Referensi','Nomor','Debit','Kredit','Saldo Berjalan'),row_key='ledger:'+str(r.journal)+':'+str(r.ordinal))
        body+=record.replace('<tr ','<tr data-ledger-journal="'+str(r.journal)+'" data-ledger-ordinal="'+str(r.ordinal)+'" ',1)
    if not value.rows:body+='<tr><td colspan="8">Tidak ada mutasi.</td></tr>'
    body+='</tbody><tfoot><tr><th scope="row" colspan="5">Total mutasi seluruh periode</th><td class="ledger-money" data-summary-label="Debit periode">'+rupiah(a.debit)+'</td><td class="ledger-money" data-summary-label="Kredit periode">'+rupiah(a.credit)+'</td><td class="ledger-money" data-summary-label="Saldo Akhir">'+balance(a.closing)+'</td></tr></tfoot></table></div>'
    values=dict(awal=selected.period.start.isoformat(),akhir=selected.period.end.isoformat(),company=str(company),mode=selected.mode,akun=selected.account,kosong='1' if selected.show_empty else '0',halaman=selected.page,per_page=selected.page_size,rincian=a.code,baris=1)
    hidden=''.join('<input type="hidden" name="'+e(k)+'" value="'+e(v)+'">' for k,v in values.items())
    opts=''.join('<option value="'+str(n)+'"'+(' selected' if n==value.limit else '')+'>'+str(n)+'</option>' for n in SIZES)
    body+='<div class="list-paging ledger-line-paging" data-ledger-line-pager><form method="get" action="'+BASE+'" data-ledger-size-form>'+hidden+'<label>Transaksi per halaman — '+e(a.name)+'<select name="baris_per_page" data-ledger-size aria-label="Transaksi per halaman '+e(a.code)+'">'+opts+'</select></label><button>Tampilkan</button></form><nav class="ledger-pager" aria-label="Halaman transaksi akun '+e(a.code)+'">'
    for page,label in [(value.page-1,'Transaksi sebelumnya'),(value.page+1,'Transaksi berikutnya')]:
        if page<1 or page>value.page and not value.has_next:continue
        href=query(selected,company,rincian=a.code,baris=page,baris_per_page=value.limit)+'#'+ident+'-title'
        body+='<a href="'+e(href)+'" data-ledger-page data-page="'+str(page)+'" data-line-size="'+str(value.limit)+'">'+label+'</a>'
    return body+'</nav></div>'+mobile.SCRIPT+'</section>'

def waiting_account(a,selected,company):
    href=query(selected,company,mode='expanded',akun=a.code,halaman=1,rincian=a.code,baris=1)
    return '<h3>'+e(a.name)+'<span class="ledger-code">'+e(a.code)+(' · Nonaktif' if not a.active else '')+'</span></h3><dl class="ledger-balances">'+''.join('<div><dt>'+label+'</dt><dd>'+value+'</dd></div>' for label,value in [('Saldo Awal',balance(a.opening)),('Mutasi debit',rupiah(a.debit)),('Mutasi kredit',rupiah(a.credit)),('Saldo Akhir',balance(a.closing))])+'</dl><p role="status">Transaksi dimuat saat akun terlihat.</p><noscript><a href="'+e(href)+'">Buka mutasi akun '+e(a.code)+'</a></noscript>'

def account_pager(selected,company,more,count=0,loading=False):
    from urllib.parse import parse_qsl
    values=dict(parse_qsl(query(selected,company,rincian=None,baris=None).split('?',1)[1]));values.pop('halaman',None);values.pop('per_page',None)
    return controls(BASE,selected.page,more,values,count=count,label='Akun per halaman',page_key='halaman',loading=loading)


def result(selected,company,report=None,details=None,account_options=()):
    details=details or {};body=STYLE+mobile.STYLE+'<div class="ledger-report" data-ledger-report data-company="'+e(company)+'" data-start="'+selected.period.start.isoformat()+'" data-end="'+selected.period.end.isoformat()+'" data-page-size="'+str(selected.page_size)+'" data-line-size="'+str(selected.line_size)+'">'
    if report is None:
        if selected.mode=='compact':body+='<section class="panel"><div class="table-wrap"><table class="ledger-compact" data-list-primary><thead><tr><th>Nama</th><th>Debit</th><th>Kredit</th></tr></thead><tbody><tr><td colspan="3">Memuat akun…</td></tr></tbody></table></div></section>'
        else:body+='<section class="panel"><h2>Rincian akun</h2><p role="status">Memuat saldo dan transaksi…</p></section>'
        return body+account_pager(selected,company,False,loading=True)+'</div>'
    body+=options(account_options)
    if not report.accounts:return body+'<section class="panel"><p class="empty" role="status">Tidak ada akun dengan saldo atau aktivitas pada filter ini. Untuk melihat akun kosong, aktifkan pilihan pada filter.</p></section>'+account_pager(selected,company,False)+'</div>'+CLIENT
    if selected.mode=='compact':
        body+='<section class="panel"><div class="table-wrap"><table class="ledger-compact" data-list-primary><caption>Compact · '+tanggal_tampil(selected.period.start)+' s.d. '+tanggal_tampil(selected.period.end)+' · Nilai rupiah (Rp)</caption><thead><tr><th scope="col">Nama</th><th scope="col" class="ledger-money">Debit</th><th scope="col" class="ledger-money">Kredit</th></tr></thead><tbody>'
        for a in report.accounts:
            ident=anchor(a.code);opened=a.code in details;href=query(selected,company,mode='expanded',akun=a.code,halaman=1,rincian=None,baris=None)
            body+='<tr data-row-key="account:'+e(a.code)+'"><th scope="row"><a class="ledger-toggle" href="'+e(href)+'" data-ledger-toggle data-account="'+e(a.code)+'" data-target="'+ident+'" aria-label="Rincian transaksi '+e(a.name)+'" aria-controls="'+ident+'" aria-expanded="'+str(opened).lower()+'">'+e(a.name)+(' (nonaktif)' if not a.active else '')+'<span class="ledger-code">'+e(a.code)+'</span></a></th><td class="ledger-money" data-label="Debit">'+rupiah(a.debit)+'</td><td class="ledger-money" data-label="Kredit">'+rupiah(a.credit)+'</td></tr>'
            body+='<tr class="ledger-detail-row" data-list-decoration id="'+ident+'"'+('' if opened else ' hidden')+'><td colspan="3"><div class="ledger-inline" data-ledger-container data-account="'+e(a.code)+'">'+(detail(details[a.code],selected,company) if opened else '<p role="status">Rincian akan dimuat saat akun dibuka.</p>')+'</div></td></tr>'
        body+='</tbody><tfoot><tr><th scope="row">Total seluruh akun pada filter</th><td class="ledger-money" data-label="Debit">'+rupiah(report.debit)+'</td><td class="ledger-money" data-label="Kredit">'+rupiah(report.credit)+'</td></tr></tfoot></table></div></section>'
    else:
        body+='<p class="ledger-note">Expanded memuat rincian akun yang terlihat secara bertahap. Total mencakup seluruh periode.</p><div data-list-items data-ledger-account-list>'
        for a in report.accounts:
            known=a.code in details
            body+='<section class="panel" data-ledger-container data-account="'+e(a.code)+'"'+('' if known else ' data-ledger-auto')+'>'+(detail(details[a.code],selected,company) if known else waiting_account(a,selected,company))+'</section>'
        body+='</div>'
    body+=account_pager(selected,company,selected.page*selected.limit<report.count,len(report.accounts))
    if selected.mode=='expanded':body+='<p><strong>Total mutasi seluruh akun pada filter:</strong> Debit '+rupiah(report.debit)+' · Kredit '+rupiah(report.credit)+'.</p>'
    body+='<p class="ledger-note">Akun induk menampilkan transaksi langsung, bukan subtotal subakun. Akun neto nol tetap tampil bila memiliki mutasi. Saldo memakai debit dikurangi kredit, dengan penanda D/K.</p></div>'
    return body+CLIENT+mobile.SCRIPT

CLIENT=r'''<script>(()=>{
 const report=[...document.querySelectorAll('[data-ledger-report]')].find(e=>e.getBoundingClientRect().width),form=document.querySelector('[data-ledger-filter]');if(!report||!form)return;
 const company=report.dataset.company,start=report.dataset.start,end=report.dataset.end,requests=new Map(),base=new URL(location.href),narrow=matchMedia('(max-width:760px)');let epoch=0,autoBusy=false,lineActive=false,scrolled=false,leaving=false;const autoQueue=[],lineStates=new Set(),lineSizes=new Map();
 const abortAll=()=>{leaving=true;epoch++;requests.forEach(r=>r.controller.abort());requests.clear();autoQueue.length=0;};
 form.addEventListener('submit',abortAll);addEventListener('pagehide',abortAll);
 function url(account,page,lineSize){const u=new URL('/buku-besar/rincian',location.origin);Object.entries({company,awal:start,akhir:end,akun:account,baris:String(page),filter_akun:base.searchParams.get('akun')||'',mode:base.searchParams.get('mode')||'compact',halaman:base.searchParams.get('halaman')||'1',per_page:String(report.dataset.pageSize),baris_per_page:String(lineSize||report.dataset.lineSize)}).forEach(([k,v])=>u.searchParams.set(k,v));return u;}
 const realRows=panel=>[...(panel.querySelector('tbody')?.children||[])].filter(row=>row.matches('[data-ledger-journal]'));
 const rowKey=row=>row.dataset.ledgerJournal+':'+row.dataset.ledgerOrdinal;
 function nextLink(pager){return [...pager.querySelectorAll('[data-ledger-page]')].find(x=>Number(x.dataset.page)>Number(pager.closest('[data-ledger-detail]').dataset.page));}
 async function load(container,page,focus=false,lineSize=null,append=false,setPreference=false){
  if(leaving)return;
  const account=container.dataset.account,previous=requests.get(account),requestedSize=lineSize||lineSizes.get(account)||Number(report.dataset.lineSize),focusedBefore=document.activeElement,sizeFocused=focusedBefore?.matches('[data-ledger-size]')&&container.contains(focusedBefore);previous?.controller.abort();
  const controller=new AbortController(),token={},generation=epoch;let timedOut=false;const timer=setTimeout(()=>{timedOut=true;controller.abort();},15000);requests.set(account,{controller,token});
  const prior=container.querySelector('[data-ledger-detail]');container.setAttribute('aria-busy','true');let state=container.querySelector('[data-ledger-load-state]');
  if(!state){state=document.createElement('p');state.dataset.ledgerLoadState='';state.setAttribute('role','status');container.append(state);}state.textContent='Memuat transaksi…';
  const oldButton=container.querySelector('.ledger-line-more'),keepFocus=oldButton===document.activeElement;if(oldButton){oldButton.setAttribute('aria-disabled','true');if(!keepFocus)oldButton.disabled=true;}
  try{
   const response=await fetch(url(account,page,requestedSize),{credentials:'same-origin',cache:'no-store',headers:{Accept:'text/html'},signal:controller.signal});const html=await response.text();
   if(generation!==epoch||requests.get(account)?.token!==token||!container.isConnected||container.closest('[hidden]'))return;
   if(!response.ok)throw Error('load');const parsed=new DOMParser().parseFromString(html,'text/html'),panel=parsed.querySelector('[data-ledger-detail]');
   if(!panel||panel.dataset.company!==company||panel.dataset.account!==account||panel.dataset.start!==start||panel.dataset.end!==end||panel.dataset.page!==String(page)||panel.dataset.mode!==(base.searchParams.get('mode')||'compact')||panel.dataset.filterAccount!==(base.searchParams.get('akun')||''))throw Error('context');
   const restoreSize=sizeFocused&&document.activeElement===focusedBefore,restoreButton=keepFocus&&document.activeElement===oldButton;
   if(append){
    if(!prior||page!==Number(prior.dataset.page)+1||panel.dataset.lineSize!==prior.dataset.lineSize||panel.dataset.fingerprint!==prior.dataset.fingerprint)throw Error('changed');
    const records=realRows(panel),known=new Set(realRows(prior).map(rowKey));if(records.length>Number(panel.dataset.lineSize)||records.some(row=>known.has(rowKey(row))))throw Error('changed');
    const tbody=prior.querySelector('tbody'),oldPager=prior.querySelector('[data-ledger-line-pager]'),freshPager=panel.querySelector('[data-ledger-line-pager]'),oldRange=prior.querySelector('[data-ledger-range]'),newRange=panel.querySelector('[data-ledger-range]');if(!tbody||!oldPager||!freshPager||!oldRange||!newRange)throw Error('shape');
    const fragment=document.createDocumentFragment();for(const row of records)fragment.append(document.importNode(row,true));tbody.append(fragment);
    for(const item of lineStates)if(item.pager===oldPager){lineObserver?.unobserve(oldPager);lineStates.delete(item);}
    oldPager.replaceWith(document.importNode(freshPager,true));prior.dataset.page=panel.dataset.page;
    const range=prior.querySelector('[data-ledger-range]'),freshRange=panel.querySelector('[data-ledger-range]');range.dataset.last=freshRange.dataset.last;range.textContent='Transaksi '+range.dataset.first+'–'+range.dataset.last+' dari '+range.dataset.total+'. Satu baris mengikuti baris jurnal asal.';
    state.remove();
   }else{container.replaceChildren(document.importNode(panel,true));}
   const remembered=Number(panel.dataset.lineSize);lineSizes.set(account,remembered);if(setPreference){report.dataset.lineSize=String(remembered);
   const field=form.querySelector('[name=baris_per_page]');if(field)field.value=String(remembered);base.searchParams.set('baris_per_page',String(remembered));history.replaceState(null,'',base);
   for(const footer of report.querySelectorAll('[data-list-key=halaman]')){const input=footer.querySelector('[name=baris_per_page]');if(input)input.value=String(remembered);for(const link of footer.querySelectorAll('nav a')){const u=new URL(link.href);u.searchParams.set('baris_per_page',String(remembered));link.href=u;}}}
   initLines();document.dispatchEvent(new Event('lajur:tables-updated'));
   if(restoreSize){container.querySelector('[data-ledger-size]')?.focus({preventScroll:true});}
   else if(focus)container.querySelector('h3')?.focus({preventScroll:true});
   else if(restoreButton){const button=container.querySelector('.ledger-line-more'),target=button&&!button.disabled?button:container.querySelector('[data-ledger-range]');if(target){target.tabIndex=-1;target.focus({preventScroll:true});}}
  }catch(error){
   if((error.name==='AbortError'&&!timedOut)||generation!==epoch||requests.get(account)?.token!==token||!container.isConnected||container.closest('[hidden]'))return;
   const changed=error.message==='changed';state.className='ledger-error';state.setAttribute('role','alert');state.textContent=changed?'Pembukuan akun berubah. Muat ulang rincian dari awal agar saldo dan transaksi berasal dari pembacaan yang sama.':append?'Baris berikutnya belum dapat dimuat. Baris yang sudah tampil tetap ada.':'Rincian belum dapat dimuat. Filter dan saldo laporan tidak diubah.';
   if(prior){const select=prior.querySelector('[data-ledger-size]');if(select)select.value=prior.dataset.lineSize;}
   const retry=document.createElement('button');retry.type='button';retry.textContent=changed?'Muat ulang dari awal':'Coba lagi';retry.addEventListener('click',()=>{retry.remove();load(container,changed?1:page,true,requestedSize,changed?false:append,setPreference);});state.append(document.createElement('br'),retry);
   for(const item of lineStates)if(container.contains(item.pager))item.blocked=true;
  }finally{clearTimeout(timer);if(requests.get(account)?.token===token){requests.delete(account);container.removeAttribute('aria-busy');if(oldButton?.isConnected){oldButton.disabled=false;oldButton.removeAttribute('aria-disabled');}}}
 }
 report.addEventListener('click',event=>{
  if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  const toggle=event.target.closest('[data-ledger-toggle]');
  if(toggle){event.preventDefault();const row=document.getElementById(toggle.dataset.target),container=row?.querySelector('[data-ledger-container]');if(!row||!container)return;
   const open=toggle.getAttribute('aria-expanded')==='true';toggle.setAttribute('aria-expanded',String(!open));row.hidden=open;
   if(open){requests.get(toggle.dataset.account)?.controller.abort();requests.delete(toggle.dataset.account);container.innerHTML='<p role="status">Rincian akan dimuat saat akun dibuka.</p>';}
   else {report.querySelectorAll('[data-ledger-toggle][aria-expanded="true"]').forEach(other=>{if(other===toggle)return;other.setAttribute('aria-expanded','false');const old=document.getElementById(other.dataset.target);if(old)old.hidden=true;requests.get(other.dataset.account)?.controller.abort();requests.delete(other.dataset.account);const content=old?.querySelector('[data-ledger-container]');if(content)content.innerHTML='<p role="status">Rincian akan dimuat saat akun dibuka.</p>';});load(container,1);}return;
  }
  const link=event.target.closest('[data-ledger-page]');if(link){const container=link.closest('[data-ledger-container]');if(!container)return;const page=Number(link.dataset.page);if(!Number.isInteger(page)||page<1||page>100000)return;event.preventDefault();load(container,page,true,Number(link.dataset.lineSize));}
 });
 const observer='IntersectionObserver'in window?new IntersectionObserver(entries=>{for(const item of entries)if(item.isIntersecting){observer.unobserve(item.target);autoQueue.push(item.target);}drain();},{rootMargin:'200px 0px'}):null;
 async function drain(){if(autoBusy)return;autoBusy=true;try{while(autoQueue.length){const node=autoQueue.shift();if(!node.isConnected)continue;await load(node,1);}}finally{autoBusy=false;}}
 function initAuto(){for(const node of report.querySelectorAll('[data-ledger-auto]:not([data-ledger-observed])')){node.dataset.ledgerObserved='1';if(observer)observer.observe(node);else{const button=document.createElement('button');button.type='button';button.textContent='Muat transaksi';button.addEventListener('click',()=>load(node,1));node.append(button);}}}
 const lineObserver='IntersectionObserver'in window?new IntersectionObserver(entries=>{for(const entry of entries){const state=[...lineStates].find(x=>x.pager===entry.target);if(state)state.near=entry.isIntersecting;}pumpLines();},{rootMargin:'120px 0px'}):null;
 async function more(state){if(lineActive||!narrow.matches)return;const link=nextLink(state.pager);if(!link)return;lineActive=true;state.near=false;try{await load(state.pager.closest('[data-ledger-container]'),Number(link.dataset.page),false,Number(link.dataset.lineSize),true);}finally{lineActive=false;}}
 function pumpLines(){if(leaving||!narrow.matches||!scrolled||lineActive)return;for(const item of lineStates)if(item.pager.isConnected&&item.near&&!item.blocked&&nextLink(item.pager)){more(item);return;}}
 function initLines(){for(const pager of report.querySelectorAll('[data-ledger-line-pager]:not([data-ledger-line-ready])')){pager.dataset.ledgerLineReady='1';const button=document.createElement('button');button.type='button';button.className='ledger-line-more';button.textContent=nextLink(pager)?'Muat lagi':'Semua transaksi sudah ditampilkan';button.disabled=!nextLink(pager);const state={pager,near:false,blocked:false};button.addEventListener('click',()=>{state.blocked=false;more(state);});pager.append(button);lineStates.add(state);lineObserver?.observe(pager);}}
 document.addEventListener('scroll',event=>{if((event.target.scrollTop||scrollY)>4){scrolled=true;pumpLines();}},{capture:true,passive:true});
 report.addEventListener('change',event=>{if(event.target.matches('[data-ledger-size]')){const c=event.target.closest('[data-ledger-container]');if(c)load(c,1,false,Number(event.target.value),false,true);}});
 report.addEventListener('submit',event=>{if(event.target.matches('[data-ledger-size-form]')){const c=event.target.closest('[data-ledger-container]');if(c){event.preventDefault();load(c,1,true,Number(event.target.querySelector('[data-ledger-size]').value),false,true);}}});
 initAuto();initLines();document.addEventListener('lajur:tables-updated',()=>{initAuto();initLines();});
 const accountInput=form.querySelector('[data-ledger-account]'),state=form.querySelector('[data-ledger-account-state]');let searchTimer,searchController,searchToken=0;
 accountInput?.addEventListener('input',()=>{clearTimeout(searchTimer);searchController?.abort();const token=++searchToken;searchTimer=setTimeout(async()=>{
  const q=accountInput.value;if(q.length>100)return;searchController=new AbortController();const u=new URL('/buku-besar/pilihan',location.origin);u.searchParams.set('company',company);u.searchParams.set('q',q);
  try{const r=await fetch(u,{credentials:'same-origin',signal:searchController.signal});if(!r.ok)throw Error('choices');const data=await r.json();if(token!==searchToken||!accountInput.isConnected||data.company!==company)return;
   let list=document.getElementById('ledger-accounts');if(!list){list=document.createElement('datalist');list.id='ledger-accounts';report.append(list);}list.replaceChildren();for(const item of data.items){const option=document.createElement('option');option.value=item.value;option.textContent=item.label;list.append(option);}state.textContent='';
  }catch(error){if(error.name!=='AbortError'&&token===searchToken)state.textContent='Pencarian akun belum tersedia. Kode yang diketik tetap dapat digunakan.';}
 },250);});
 addEventListener('pagehide',()=>{clearTimeout(searchTimer);searchController?.abort();searchToken++;});
})();</script>'''
