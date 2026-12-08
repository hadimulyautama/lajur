"""Shared transaction-list presentation over one server-paged table, no data fetch."""
from datetime import date,datetime
from html import escape
import re
from uuid import UUID
from zoneinfo import ZoneInfo
from .tampilan_tanggal import tanggal_tampil

MONTHS=('Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember')


def month(day):
    if isinstance(day,datetime):day=day.astimezone(ZoneInfo('Asia/Jakarta')).date()if day.tzinfo else day.date()
    if type(day)is str:
        try:day=date.fromisoformat(day)
        except ValueError:day=None
    return (day.strftime('%Y-%m'),MONTHS[day.month-1]+' '+str(day.year))if type(day)is date else('unknown','Tanggal belum tersedia')


def heading(day,columns):
    key,label=month(day)
    return '<tr class="transaction-month" data-list-decoration="month" data-transaction-month="'+key+'"><td colspan="'+str(columns)+'"><h3>'+escape(label)+'</h3></td></tr>'


def _url(value):
    if type(value)is not str:return''
    purchase=re.fullmatch(r'/pembelian-aset/dokumen/([^/?#]+)(?:\?tab=(penawaran|pemesanan|penerimaan|tagihan))?',value)
    if purchase:
        try:ident=str(UUID(purchase[1]))
        except ValueError:return''
        return '/pembelian-aset/dokumen/'+ident+('?tab='+purchase[2]if purchase[2]else'')
    match=re.fullmatch(r'/(biaya/dokumen|biaya/berulang|biaya-terutang|biaya-dibayar-di-muka|penjualan(?:/(?:barang|penawaran|pemesanan|pengiriman))?|pembelian/(?:tagihan|dokumen)|aset-tetap|pembelian-aset|penawaran-aset|persediaan/(?:saldo-awal|transfer|gudang|barang)|manufaktur(?:/konversi)?|produk|kontak|pajak|jurnal|jurnal-umum(?:/berulang)?|jurnal-manual(?:/draf)?)/([^/]+)',value)
    if not match:return''
    try:ident=str(UUID(match[2]))
    except ValueError:return''
    return '/'+match[1]+'/'+ident


def row(cells,*,day=None,url='',number='',party='',amount='',status='',status_kind='neutral',marker='',balance='',row_key=''):
    """Retain desktop cells; one visible native link represents the whole mobile card."""
    if not cells:raise ValueError('Kolom transaksi belum tersedia.')
    e=lambda value:escape(str(value),quote=True)
    target=_url(url);key,label=month(day)
    kind=status_kind if status_kind in('neutral','success','warning','danger','info')else'neutral'
    label=' · '.join(str(value)for value in(party,number,amount,tanggal_tampil(day)if day is not None else'',status)if value is not None and str(value))
    tag='a'if target else'div'
    card='<'+tag+' class="transaction-mobile-card"'+(' href="'+e(target)+'" aria-label="'+e(label)+'"'if target else'')+'>'
    card+='<span class="transaction-party">'+e(party or number or'Nama belum tersedia')+'</span>'+('<span class="transaction-amount">'+e(amount)+'</span>'if amount not in('',None)else'')
    card+=('<span class="transaction-number">'+e(number)+'</span>'if number else'')+('<span class="transaction-date">'+e(tanggal_tampil(day))+'</span>'if day is not None else'')
    if status or marker:card+='<span class="transaction-meta">'+('<span class="transaction-state transaction-state--'+kind+'">'+e(status)+'</span>'if status else'')+('<span class="transaction-marker">'+e(marker)+'</span>'if marker else'')+'</span>'
    card+=('<span class="transaction-balance">'+e(balance)+'</span>'if balance else'')+'</'+tag+'>'
    def cell(value,first=False):
        html,attrs=value if isinstance(value,tuple)else(value,{})
        if any(name not in('class','data-label','scope','data-mobile-actions')for name in attrs):raise ValueError('Atribut kolom transaksi tidak dikenal.')
        attributes=''.join(' '+name+'="'+e(value)+'"'for name,value in attrs.items())
        content=('<div class="'+('transaction-shared-actions'if attrs.get('data-mobile-actions')=='1'else'transaction-desktop')+'">'+html+'</div>'+card)if first else html
        return '<td'+attributes+'>'+content+'</td>'
    return '<tr data-transaction-row data-row-key="'+e(row_key or target)+'" data-transaction-month="'+key+'">'+''.join(cell(value,i==0)for i,value in enumerate(cells))+'</tr>'


def record_cells(cells,*,labels):
    """Original field HTML once; usable for incomplete legacy DTOs without a key."""
    if not cells or len(cells)!=len(labels):raise ValueError('Label dan kolom riwayat tidak cocok.')
    output=''
    for value,label in zip(cells,labels):
        html,attrs=value if isinstance(value,tuple)else(value,{})
        if any(name not in('class','data-label','scope','data-mobile-actions')for name in attrs):raise ValueError('Atribut kolom riwayat tidak dikenal.')
        attrs=dict(attrs,**{'data-record-label':str(label)})
        output+='<td'+''.join(' '+key+'="'+escape(str(value),quote=True)+'"'for key,value in attrs.items())+'>'+html+'</td>'
    return output


def record_row(cells,*,labels,row_key):
    """A history/report record has no invented primary link or financial summary."""
    if type(row_key)is not str or not row_key.strip()or len(row_key)>500:raise ValueError('Identitas riwayat wajib tersedia.')
    return '<tr data-record-row data-row-key="'+escape(row_key,quote=True)+'">'+record_cells(cells,labels=labels)+'</tr>'


STYLE='''<style>
table[data-transaction-list]{--transaction-success-bg:#eaf3ec;--transaction-success:#20563d;--transaction-warning-bg:#fff6de;--transaction-warning:#755111;--transaction-danger-bg:#fff0ee;--transaction-danger:#9b2929}
html[data-theme=dark] table[data-transaction-list]{--transaction-success-bg:#253e32;--transaction-success:#b1e2c1;--transaction-warning-bg:#3a3424;--transaction-warning:#f4d68f;--transaction-danger-bg:#3d2822;--transaction-danger:#f8b4a4}
table[data-transaction-list] .transaction-mobile-card,table[data-transaction-list] .transaction-month{display:none}
@media screen and (max-width:760px){
 main [data-transaction-container]{display:block!important}
 main table[data-record-list]{display:block;min-width:0!important;width:100%;max-width:100%;border:0}
 main table[data-record-list] thead{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);clip-path:inset(50%);white-space:nowrap;border:0}
 main table[data-record-list] tbody{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;min-width:0}
 main table[data-record-list] tr[data-record-row][hidden]{display:none!important}
 main table[data-record-list] tr[data-record-row]{display:block;min-width:0;padding:12px 14px;border:1px solid var(--line,#d4dfd7);border-radius:10px;background:var(--surface,#fff)}
 main table[data-record-list] tr[data-record-row]>td{display:block!important;min-width:0;max-width:100%;padding:8px 0;border:0;text-align:left;white-space:normal;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
 main table[data-record-list] tr[data-record-row]>td[hidden]{display:none!important}
 main table[data-record-list] td[data-record-label]::before{content:attr(data-record-label);display:block;margin:0 0 4px;font-size:12px;font-weight:650;color:var(--muted,#53665b)}
 main table[data-record-list] td :is(a,button,summary){display:inline-flex;align-items:center;min-height:44px;margin-right:10px}
 main table[data-record-list] td :is(form,details){max-width:100%;min-width:0}
 main table[data-record-list] td small{display:block;margin-top:4px;white-space:normal}
 main [data-record-items]{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;padding-left:0;list-style:none}
 main [data-record-items]>:is(li,article){min-width:0;border:1px solid var(--line,#d4dfd7);border-radius:10px;padding:12px 14px;margin:0;background:var(--surface,#fff);overflow-wrap:anywhere}
 main [data-record-items]>:is(li,article) :is(a,button,summary){min-height:44px;display:inline-flex;align-items:center;margin-right:10px}

 main table[data-transaction-list]{display:block;min-width:0!important;width:100%;max-width:100%;border:0}
 main table[data-transaction-list] caption,main table[data-record-list] caption{display:block;width:100%;text-align:left;white-space:normal}
 main table[data-transaction-list] thead{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);clip-path:inset(50%);white-space:nowrap;border:0}
 main table[data-transaction-list] tbody{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;width:100%;min-width:0}
 main table[data-transaction-list] tbody tr[data-transaction-row]{display:block;padding:0;border:0;background:none;min-width:0}
 main table[data-transaction-list] tbody tr[data-transaction-row]>td{display:none}
 main table[data-transaction-list] tbody tr[data-transaction-row]>td:not(:first-child):not([data-mobile-actions]){display:none!important}
 main table[data-transaction-list] tbody tr[data-transaction-row]>td:first-child{display:block;padding:0;border:0;min-width:0}
 main table[data-transaction-list] tbody tr[data-transaction-row]>td:first-child::before{content:none}
 main table[data-transaction-list] .transaction-desktop{display:none}
 main table[data-transaction-list] tbody tr[data-transaction-row]>td[data-mobile-actions="1"]{display:block;padding:8px 10px;border:1px solid var(--line,#d4dfd7);border-radius:8px}
 .transaction-shared-actions{min-height:44px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
 main table[data-transaction-list] [data-mobile-actions="1"] :is(input,button,a){min-height:44px}
 main table[data-transaction-list] .transaction-mobile-card{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:6px 12px;align-items:start;min-height:110px;min-width:0;border:1px solid var(--line,#d4dfd7);border-radius:10px;padding:13px 14px;background:var(--surface,#fff);color:var(--ink,#1b3027)!important;text-decoration:none;line-height:1.4}
 main table[data-transaction-list] a.transaction-mobile-card:hover{background:var(--soft,#edf3ee)}
 main table[data-transaction-list] a.transaction-mobile-card:focus-visible{outline:3px solid var(--focus,#28754e);outline-offset:3px}
 .transaction-mobile-card>span{min-width:0;overflow-wrap:anywhere}
 main table[data-transaction-list] .transaction-mobile-card:not(:has(.transaction-amount)){min-height:72px}
 .transaction-mobile-card:not(:has(.transaction-amount)) .transaction-party{grid-column:1/-1}
 .transaction-party{grid-column:1/-1;font-size:14px;font-weight:700}.transaction-amount{grid-column:1/-1;font-size:clamp(14px,4.4vw,18px);font-weight:750;text-align:right;white-space:nowrap;overflow-wrap:normal;word-break:normal;font-variant-numeric:tabular-nums}
 .transaction-mobile-card>.transaction-amount{overflow-wrap:normal;word-break:normal;white-space:nowrap}
 .transaction-mobile-card>.transaction-balance{overflow-wrap:normal;word-break:normal}
 .transaction-number,.transaction-date{font-size:12px;color:var(--muted,#53665b)}.transaction-date{text-align:right;font-variant-numeric:tabular-nums}
 .transaction-meta{display:flex;align-items:center;gap:6px;flex-wrap:wrap;grid-column:1/-1;font-size:11px;color:var(--muted,#53665b)}
 .transaction-state{display:inline-flex;padding:3px 7px;border-radius:6px;background:var(--soft,#edf3ee);color:var(--ink,#1b3027);font-weight:650}.transaction-state--success{background:var(--transaction-success-bg,#eaf3ec);color:var(--transaction-success,#20563d)}.transaction-state--warning{background:var(--transaction-warning-bg,#fff6de);color:var(--transaction-warning,#755111)}.transaction-state--danger{background:var(--transaction-danger-bg,#fff0ee);color:var(--transaction-danger,#9b2929)}
 .transaction-marker{font-weight:600}.transaction-balance{grid-column:1/-1;overflow-wrap:normal;word-break:normal;font-size:12px;text-align:right;color:var(--muted,#53665b);font-variant-numeric:tabular-nums}
 main table[data-transaction-list] tbody .transaction-month{display:block;border:0;background:none;padding:10px 0 0;border-radius:0;min-width:0}
 main table[data-transaction-list] .transaction-month>td{display:block;padding:0;border:0;text-align:left!important}main table[data-transaction-list] .transaction-month h3{text-align:left!important;margin:0;font-size:14px;line-height:1.5;color:var(--muted,#53665b);font-weight:700}
 main table[data-transaction-list] .transaction-month[hidden]{display:none!important}
 .biaya-surface:has(>.biaya-list-panel)>.biaya-filters{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
 .biaya-surface:has(>.biaya-list-panel)>.biaya-filters>label{min-width:0;grid-column:auto}
 .biaya-surface:has(>.biaya-list-panel)>.biaya-filters>.biaya-search,.biaya-surface:has(>.biaya-list-panel)>.biaya-filters>details,.biaya-surface:has(>.biaya-list-panel)>.biaya-filters>.biaya-filter-actions{grid-column:1/-1}
 .biaya-surface:has(>.biaya-list-panel)>.biaya-filters :is(input,select){font-size:16px;min-width:0}
}
@media screen and (max-width:389px){.biaya-surface:has(>.biaya-list-panel)>.biaya-filters{grid-template-columns:minmax(0,1fr)}}
</style>'''

SCRIPT=r'''<script>(()=>{
 if(document.documentElement.dataset.transactionListsReady==='1'){document.dispatchEvent(new CustomEvent('lajur:tables-updated'));return;}
 document.documentElement.dataset.transactionListsReady='1';
 const narrow=matchMedia('(max-width:760px)');
 function reconcile(){
  for(const body of document.querySelectorAll('table[data-transaction-list] tbody,table[data-record-list] tbody,[data-record-items]')){
   const keys=new Set();
   for(const row of [...body.children]){
    if(!(row.matches('[data-transaction-row]')||row.matches('[data-record-row]'))||!row.dataset.rowKey)continue;
    if(keys.has(row.dataset.rowKey))row.remove();else keys.add(row.dataset.rowKey);
   }
   let previous='',pending=null;
   for(const row of body.children){
    if(row.matches('[data-list-decoration="month"]')){row.hidden=true;pending=row;}
    else if(row.matches('[data-transaction-row]')||row.matches('[data-record-row]')){
     if(pending&&pending.dataset.transactionMonth===row.dataset.transactionMonth&&row.dataset.transactionMonth!==previous)pending.hidden=false;
     previous=row.dataset.transactionMonth||'';pending=null;
    }
   }
   const panel=body.closest('section');let footer=panel?.querySelector('[data-list-paging]');
   if(!footer){for(let node=panel?.nextElementSibling,step=0;node&&step<4;node=node.nextElementSibling,step++){if(node.matches('[data-list-paging]')){footer=node;break;}if(node.matches('section,form,details'))break;}}
   if(body.closest('table[data-transaction-list]')&&narrow.matches&&footer?.dataset.infiniteReady==='1'){const status=footer.querySelector('[role=status]');if(status)status.textContent=body.querySelectorAll('[data-transaction-row],[data-record-row]').length+' baris ditampilkan';}
  }
 }
 reconcile();document.addEventListener('lajur:tables-updated',reconcile);
 narrow.addEventListener('change',()=>queueMicrotask(reconcile));
})();</script>'''
