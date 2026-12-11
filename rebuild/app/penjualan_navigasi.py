"""Sales presentation shared by existing routes; no queries, writes or tab semantics."""
from html import escape
import os
from .navigasi_halaman import halaman

STYLE = '''<style>
.sales-tools{margin:16px 0 24px}.sales-type-report{display:flex;align-items:end;flex-wrap:wrap;gap:16px 24px;border-block:1px solid var(--line);padding:12px 0;margin-bottom:18px}.sales-tools .sales-type-report>.page-sections{flex:1;min-width:240px;margin:0;border:0;padding:0}.sales-reports>p{margin:0 0 8px;font-size:13px;font-weight:650;color:var(--muted)}.sales-reports a,.sales-reports [aria-current=page]{display:inline-flex;align-items:center;gap:8px;min-height:44px;color:var(--link);text-underline-offset:4px}.sales-reports [aria-current=page]{font-weight:700;color:var(--ink)}.sales-reports a:focus-visible{outline:3px solid var(--link);outline-offset:3px}.sales-tools .page-sections{margin:0 0 18px}.sales-tools .page-sections-title{color:var(--muted)}.sales-tools .page-sections{border-color:var(--line)}.sales-tools .page-sections a{color:var(--link)}.sales-tools .page-sections [aria-current=page]{color:var(--ink)}
.sales-actions{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}.sales-actions .action{display:inline-flex;align-items:center;gap:8px}.sales-actions .sales-secondary-link{display:inline-flex;align-items:center;min-height:44px;color:var(--link);text-underline-offset:4px}.sales-note{color:var(--muted);font-size:14px;max-width:78ch}
.sales-search{display:flex;align-items:end;gap:12px;margin:20px 0 20px;max-width:720px}.sales-search label{flex:1;min-width:0;margin:0}.sales-search input{margin-top:6px}.sales-search button,.sales-editor button.sales-secondary{background:var(--surface);color:var(--link);border:1px solid var(--line)}
.sales-date-caption{display:block;font-size:12px;font-weight:400;color:var(--muted);margin-top:5px}.sales-status{display:inline-flex;align-items:center;min-height:28px;padding:3px 10px;border:1px solid var(--line);border-radius:999px;background:var(--soft);color:var(--ink);font-size:13px;font-weight:650;max-width:100%;overflow-wrap:anywhere}
.sales-list td:last-child,.sales-list th:last-child{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.sales-list td:first-child a{font-weight:650}.sales-document h2{font-size:22px;margin-bottom:10px}.sales-document h3{font-size:16px;margin:24px 0 12px}.sales-document .sales-meta{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px 24px;margin:22px 0}.sales-meta>div{min-width:0}.sales-meta dt{font-size:13px;font-weight:650;color:var(--muted)}.sales-meta dd{margin:3px 0 0;overflow-wrap:anywhere}
.sales-document .sales-amounts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:22px 0}.sales-amounts>div{padding:16px;background:var(--soft);border:1px solid var(--line);border-radius:10px;min-width:0}.sales-amounts dt{font-size:13px;color:var(--muted);margin-bottom:6px}.sales-amounts dd{margin:0;font-size:22px;font-weight:750;white-space:nowrap;overflow-wrap:normal;font-variant-numeric:tabular-nums}
.sales-document .sales-lines table{min-width:560px}.sales-document .sales-lines th:first-child,.sales-document .sales-lines td:first-child{min-width:180px}.sales-document .sales-lines th:nth-child(n+2),.sales-document .sales-lines td:nth-child(n+2){min-width:110px;white-space:nowrap;overflow-wrap:normal;font-variant-numeric:tabular-nums;text-align:right}
.sales-document-actions{border-block:1px solid var(--line);margin:22px 0;padding:0 0 8px}.sales-document-actions h3{margin:14px 0 4px}.sales-evidence,.sales-payment details{border:1px solid var(--line);border-radius:10px;margin-top:18px;padding:0 16px}.sales-evidence>summary,.sales-payment summary{min-height:48px;align-content:center;cursor:pointer;font-weight:650;color:var(--link);overflow-wrap:anywhere}.sales-evidence[open],.sales-payment details[open]{padding-bottom:16px}.sales-capability{font-size:14px;color:var(--muted);margin:0 0 16px}.sales-editor fieldset{min-width:0}.sales-editor .invoice-cancel{display:inline-flex;min-height:44px;align-items:center}.sales-payment form{max-width:640px}
@media(max-width:760px){.sales-actions{align-items:stretch;flex-direction:column}.sales-actions .action{justify-content:center}.sales-search{align-items:stretch;flex-direction:column}.sales-search button{align-self:flex-start}.sales-document .sales-meta{grid-template-columns:minmax(0,1fr)}.sales-document .sales-amounts{grid-template-columns:minmax(0,1fr);gap:8px}.sales-amounts>div{padding:12px}.sales-amounts dd{font-size:18px}.sales-evidence,.sales-payment details{padding-inline:12px}}
</style>'''

PLUS = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true" focusable="false"><path d="M12 5v14M5 12h14"/></svg>'

def txt(value):
    return escape(str(value), quote=True)


def header(current, *, action=None, deleted=False):
    from . import penawaran,pemesanan,pengiriman
    primary=''
    if penawaran.enabled()or os.getenv('LAJUR_SALES_RETURN74_ENABLED')=='1':
        from .faktur_jasa_web import enabled as invoices_enabled
        groups=[]
        if penawaran.enabled():groups.append(('penawaran',penawaran.BASE,'Penawaran'))
        if pemesanan.enabled():groups.append(('pemesanan',pemesanan.BASE,'Pemesanan'))
        if pengiriman.enabled():groups.append(('pengiriman',pengiriman.BASE,'Pengiriman'))
        if invoices_enabled():groups.append(('tagihan','/penjualan','Tagihan'))
        if os.getenv('LAJUR_SALES_RETURN74_ENABLED')=='1':groups.append(('retur','/penjualan/retur','Retur'))
        primary=halaman('Penjualan',groups,current if current in ('penawaran','pemesanan','pengiriman','retur') else 'tagihan')
    if current in ('penawaran','pemesanan','pengiriman','retur'):
        controls='<a class="action" href="'+txt(action[0])+'">'+PLUS+txt(action[1])+'</a>' if action else ''
        return STYLE+'<div class="sales-tools">'+primary+('<div class="sales-actions">'+controls+'</div>' if controls else '')+'</div>'
    # Invoice types remain visible as sibling page choices in either collection.
    links=[('jasa','/penjualan','Faktur Jasa'),('barang','/penjualan/barang','Faktur Barang')]
    types=halaman('Jenis Tagihan',links,current)
    report=('<span aria-current="page">Umur Piutang</span>' if current=='piutang' else '<a href="/penjualan/piutang">Umur Piutang<span aria-hidden="true">→</span></a>')
    nav='<div class="sales-type-report">'+types+'<nav class="sales-reports" aria-label="Laporan Penjualan"><p>Laporan</p>'+report+'</nav></div>'
    controls=''
    if action:controls='<a class="action" href="'+txt(action[0])+'">'+PLUS+txt(action[1])+'</a>'
    if deleted:controls+='<a class="sales-secondary-link" href="/penjualan/riwayat-dihapus">Riwayat faktur jasa dihapus</a>'
    return STYLE+'<div class="sales-tools">'+primary+nav+('<div class="sales-actions">'+controls+'</div>' if controls else '')+'</div>'


def badge(state):
    return '<span class="sales-status">'+txt(state)+'</span>'


def amounts(pairs):
    return '<dl class="sales-amounts">'+''.join('<div><dt>'+txt(k)+'</dt><dd>'+txt(v)+'</dd></div>' for k,v in pairs)+'</dl>'


def metadata(pairs):
    return '<dl class="sales-meta">'+''.join('<div><dt>'+txt(k)+'</dt><dd>'+txt(v)+'</dd></div>' for k,v in pairs)+'</dl>'


SCRIPT = r'''<script>(()=>{
 const editor=document.querySelector('.sales-editor[data-sales-ready="1"]');
 if(editor){const current=document.querySelector('#page-breadcrumb [aria-current="page"]');const mode={create:'Tambah',draft:'Draf',copy:'Duplikat'}[editor.dataset.salesMode];if(current&&mode)current.textContent=mode;}
 let next=0;
 document.querySelectorAll('.sales-editor input[type="date"],.sales-payment input[type="date"],.sales-search input[type="date"]').forEach(input=>{
  if(input.dataset.salesDateBound)return;input.dataset.salesDateBound='1';
  const hint=document.createElement('small');hint.className='sales-date-caption';hint.setAttribute('aria-hidden','true');
  do{hint.id='sales-date-caption-'+next++;}while(document.getElementById(hint.id));
  input.insertAdjacentElement('afterend',hint);input.setAttribute('aria-describedby',[input.getAttribute('aria-describedby'),hint.id].filter(Boolean).join(' '));
  const show=()=>{const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(input.value);hint.textContent=m?'Tanggal dipilih: '+m[3]+'-'+m[2]+'-'+m[1]+' (DD-MM-YYYY)':'Pilih tanggal (tanggal–bulan–tahun)';};
  input.addEventListener('input',show);input.addEventListener('change',show);show();
 });
})();</script>'''
