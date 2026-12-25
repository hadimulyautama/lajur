"""Payment presentation shared by routers; no dependency on either router."""
from urllib.parse import urlencode
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from . import pembelian_bayar as domain,pembelian_barang as purchase,pembelian_bayar_gate as gate
from .produk_web import text
from .tampilan_rupiah import rupiah
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
PURCHASE_BASE="/pembelian/tagihan"
PAYMENT_BASE="/pembelian/pembayaran"
STYLE='<style>.payment-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:16px 0}.payment-summary p{margin:0;padding:14px;border:1px solid #b4ccbb;border-radius:10px;min-width:0;overflow-wrap:anywhere}.payment-summary strong{display:block;font-size:1.25rem;font-variant-numeric:tabular-nums;white-space:nowrap}.payment-summary .remaining{background:#eef6ef;border-color:#2e633c}.payment-card{padding:16px;border:1px solid #cad7ce;border-radius:10px;margin:12px 0;overflow-wrap:anywhere}.payment-card .amount{font-weight:700;white-space:nowrap;font-variant-numeric:tabular-nums}.payment-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.payment-fields>*{min-width:0;overflow-wrap:anywhere}@media(max-width:1050px){.payment-summary,.payment-fields{grid-template-columns:minmax(0,1fr)}}</style>'

def summary_html(invoice,state):
    status='Dikoreksi' if invoice['pengganti'] else 'Dihapus' if invoice['pembalik'] else domain.status(state.get('settled',state['paid']),invoice['total'])
    cards=''.join('<p'+(' class="remaining"' if label=='Sisa utang' else '')+'>'+label+'<strong>'+rupiah(value)+'</strong></p>' for label,value in [('Nilai tagihan',invoice['total']),('Pembayaran dan alokasi DP'if state.get('allocated',0)else'Dibayar',state.get('settled',state['paid'])),('Sisa utang',state['remaining'])])
    # Historical invoice totals are never presented as a current payable.
    if invoice['pengganti'] or invoice['pembalik']:return '<p>Status dokumen: '+status+' · nilai versi ini merupakan histori; utangnya telah dibalik.</p>'
    return '<p>Status pembayaran: <strong>'+status+'</strong></p><div class="payment-summary">'+cards+'</div>'

def parts(conn,invoice,page=1):
    """Status, the amounts with the next step, and the payment history, for the page to place."""
    st=domain.state(conn,invoice,page=page);status='Dikoreksi' if invoice['pengganti'] else 'Dihapus' if invoice['pembalik'] else domain.status(st.get('settled',st['paid']),invoice['total'])
    summary,history=_summary(conn,invoice,st),_history(conn,invoice,st,page)
    return status,summary,history

def _summary(conn,invoice,st):
    out=STYLE+summary_html(invoice,st)
    if not st['installed']:return out+'<p>Pembayaran pembelian sedang disiapkan.</p>'
    active=not invoice['pembalik'] and not invoice['pengganti']
    if active and st['remaining']>0:
        out+=('<p><a class="action" href="'+PURCHASE_BASE+'/'+str(invoice['id'])+'/bayar">Catat pembayaran</a></p>' if gate.writable() else '<p>Pencatatan pembayaran sedang dijeda.</p>')
    if active:
        from . import purchase_payments_panel
        out=STYLE+purchase_payments_panel.markup('direct',invoice['id'],invoice['pemasok'],invoice['nomor'],writable=gate.writable(),native=out[len(STYLE):])
    return out

def _history(conn,invoice,st,page):
    if not st['installed']:return ''
    out='<h2 id="riwayat-pembayaran">Riwayat pembayaran</h2>'
    if not st['history']:return out+history_controls([],'bayar_page','Pembayaran per halaman')+('<p>Halaman riwayat ini kosong. <a href="'+PURCHASE_BASE+'/'+str(invoice['id'])+'">Buka halaman awal</a></p>' if st['has_history'] else '<p>Belum ada pembayaran untuk versi tagihan ini.</p>')
    out+='<div data-list-items data-record-items>'
    from .nomor_jurnal import labels
    numbers=labels(conn,[r[7] for r in st['history']])
    reversals={r[1]:r for r in st['history'] if r[2]=='balik'}
    for rid,source,kind,when,amount,cash,name,journal,ref,created in st['history']:
        if kind!='bayar':continue
        rev=reversals.get(rid)
        group=st.get('groups',{}).get(str(rid));action=st.get('payment_actions',{}).get(str(rid));single=st.get('singles',{}).get(str(rid))
        out+='<article class="payment-card" data-row-key="payment:'+str(rid)+'"><p><strong>'+tanggal_tampil(when)+'</strong> · '+('Dikoreksi'if single and single['status']=='corrected'else'Dihapus' if rev else 'Tercatat')+'</p><p>'+text(cash)+' · '+text(name)+'</p><p class="amount">'+rupiah(amount)+'</p><p>'+text(ref or 'Tanpa referensi')+'</p><p><a href="/jurnal/'+str(journal)+'">'+text(numbers.get(journal,'Jurnal pembayaran'))+'</a></p>'
        if group:out+='<p><a href="'+text(group['detail_path'])+'">'+text(group['number'])+' · Pembayaran gabungan</a></p>'
        if single:
            return_to=domain.invoice_url(invoice,invoice['id'])+'?'+urlencode(dict(bayar_page=page,per_page=list_size()))+'#riwayat-pembayaran'
            suffix='?'+urlencode({'from':return_to})
            out+='<p><a href="'+text(single['detail_path']+suffix)+'">Buka pembayaran</a>'
            if gate.writable()and single['can_update']:out+=' · <a href="'+text(single['detail_path']+'/ubah'+suffix)+'">Ubah</a>'
            if gate.writable()and single['can_delete']:out+=' · <a href="'+text(single['detail_path']+'/hapus'+suffix)+'">Hapus pembayaran</a>'
            out+='</p>'
        if rev:out+='<p>Pembalik '+tanggal_tampil(rev[3])+' · <a href="/jurnal/'+str(rev[7])+'">'+text(numbers.get(rev[7],'Buka jurnal pembalik'))+'</a></p>'
        elif not group and not single and gate.writable()and(action is None or action['can_delete']):out+='<p><a href="'+PAYMENT_BASE+'/'+str(rid)+'/hapus">Hapus pembayaran</a></p>'
        if not rev and action and not action['can_delete']and action.get('hold_reason'):out+='<p>'+text(action['hold_reason'])+'</p>'
        out+='<p>Dicatat '+waktu_tampil(created)+'.</p></article>'
    out+='</div>'+history_controls([r for r in st['history'] if r[2]=='bayar']+([None] if st['more'] else []),'bayar_page','Pembayaran per halaman')
    if st.get('groups'):out+='<p>Riwayat ini memuat pembayaran kas/bank. Pembayaran gabungan dikelola sebagai satu dokumen melalui tautannya; alokasi DP ditampilkan pada ringkasan.</p>'
    return out
