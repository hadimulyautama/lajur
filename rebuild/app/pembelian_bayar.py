"""One purchase invoice payment; stock and tax are outside this event."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from . import pembelian_barang as purchase, pembelian_bayar_gate as gate
from .isian_persediaan import baca_form
from .kas_bank import KELOMPOK
from .jurnal import nilai_minor,JurnalTidakValid
IsianTidakValid=purchase.IsianTidakValid
FIELDS=('csrf','company','permintaan','tagihan','tanggal','akun_kas','jumlah','referensi','fingerprint')
DELETE_FIELDS=('csrf','company','permintaan','tagihan','sumber','referensi','fingerprint')
PAID_SQL="coalesce((SELECT sum(CASE WHEN pp.jenis='bayar' THEN pp.jumlah::numeric ELSE -pp.jumlah::numeric END) FROM lajur.pembayaran_pembelian pp WHERE(pp.perusahaan_id,pp.tagihan_id)=(h.perusahaan_id,h.id)),0)"

def paid_sql(conn):
    from . import supplier_money_read71 as supplier_money
    return supplier_money.INVOICE_PAID_SQL if supplier_money.installed(conn)else PAID_SQL

def invoice_source(conn,ident):
    """Typed read adapter only; payment27 remains the only payment writer."""
    old=purchase.source(conn,ident)
    if old:return old
    if conn.execute("SELECT to_regprocedure('lajur.baca_penyelesaian_pembelian69(text,jsonb)')IS NOT NULL").fetchone()!=(True,):return None
    from psycopg.types.json import Jsonb
    from datetime import date
    import psycopg
    company=conn.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
    try:
        with conn.transaction():
            data=conn.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('document',Jsonb(dict(company_id=str(company),id=str(ident),document_kind=None,account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None)))).fetchone()[0]
    except psycopg.errors.NoDataFound:return None
    summary=data['summary'];document=data['document'];values=document['input']
    if document['kind']!='invoice':return None
    return dict(id=ident,akar=ident,asal=None,jenis='masuk'if summary['status']=='active'else'balik',versi=document['revision'],
        nomor=summary['number'],gudang=document['source']['warehouse']['value'],pemasok=summary['supplier']['value'],
        tanggal=date.fromisoformat(summary['date']),tanggal_faktur=date.fromisoformat(values['invoice_on']),
        jatuh_tempo=date.fromisoformat(values['due_on'])if values['due_on']else None,nomor_faktur=values['vendor_number'],
        akun_utang=values['payable_account'],referensi=values['reference'],total=int(summary['total_minor']),
        snapshot=dict(pemasok=dict(id=summary['supplier']['value'],nama=summary['supplier']['label'])),
        pembalik=None,pengganti=None,detail_url=summary['detail_path'],remaining_at_read=int(summary['remaining_minor']))

def invoice_url(invoice,identifier):
    # Unknown ACK recovery must not need a second database lookup after commit.
    # This read-only resolver routes both legacy and receipt-backed invoices.
    if not invoice:return '/pembelian/pembayaran/tagihan/'+str(identifier)
    return invoice.get('detail_url','/pembelian/tagihan/'+str(identifier))

def parse(data,mode='bayar'):
    if mode not in ('bayar','hapus'):raise IsianTidakValid('Tindakan pembayaran tidak tersedia.')
    values=baca_form(data,FIELDS if mode=='bayar' else DELETE_FIELDS,(),0,IsianTidakValid)
    if values['aksi'] not in ('hitung','simpan'):raise IsianTidakValid('Aksi pembayaran tidak tersedia.')
    return values

def parameters(values,mode):
    invoice=purchase.stock.uuid(values['tagihan'],'tagihan')
    ref=purchase._reference(values['referensi'])
    if mode=='hapus':return invoice,None,None,None,ref,purchase.stock.uuid(values['sumber'],'pembayaran asal')
    day=purchase._day(values['tanggal'],'Tanggal pembayaran')
    cash=values['akun_kas']
    if not purchase.persediaan.KODE_AKUN.fullmatch(cash):raise IsianTidakValid('Pilih rekening kas/bank.')
    raw=values['jumlah']
    if type(raw) is not str or len(raw)>18:raise IsianTidakValid('Isi jumlah pembayaran rupiah positif maksimal dua desimal.')
    try:amount=nilai_minor(raw.replace(',','.'))
    except JurnalTidakValid:raise IsianTidakValid('Isi jumlah pembayaran rupiah positif tanpa pemisah ribuan, maksimal dua desimal.') from None
    if not 1<=amount<=100000000000000:raise IsianTidakValid('Jumlah pembayaran harus positif dan tidak melebihi batas jurnal.')
    return invoice,day,cash,amount,ref,None

def payload(ident,values,mode):
    invoice,day,cash,amount,ref,source=parameters(values,mode)
    return dict(id=str(ident),tagihan=str(invoice),fingerprint=values['fingerprint'],tanggal=day.isoformat() if day else None,
                akun_kas=cash,jumlah=amount,referensi=ref,asal=str(source) if source else None)

def known(conn,actor,ident,values,mode):
    key=purchase._request(values);expected=payload(ident,values,mode)
    row=conn.execute('SELECT id,pengguna_id,payload FROM lajur.pembayaran_pembelian WHERE permintaan_id=%s',(key,)).fetchone()
    if not row:return None
    if str(row[1])!=str(actor) or row[2]!=expected:raise IsianTidakValid('Request sudah digunakan untuk isian atau pengguna lain. Jangan membuat pembayaran baru.')
    return row[0]

def preview(conn,ident,values,mode):
    invoice,day,cash,amount,ref,source=parameters(values,mode)
    if mode=='hapus':
        return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_hapus_pembayaran_pembelian(%s,%s,%s,%s)s)x",(ident,invoice,source,ref)).fetchone()
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_pembayaran_pembelian(%s,%s,%s,%s,%s,%s)s)x",(ident,invoice,day,cash,amount,ref)).fetchone()

def store(conn,ident,values,mode):
    key=purchase._request(values);invoice,day,cash,amount,ref,source=parameters(values,mode)
    if mode=='hapus':
        return conn.execute('SELECT lajur.simpan_hapus_pembayaran_pembelian(%s,%s,%s,%s,%s,%s)',(ident,invoice,source,key,values['fingerprint'],ref)).fetchone()[0]
    return conn.execute('SELECT lajur.simpan_pembayaran_pembelian(%s,%s,%s,%s,%s,%s,%s,%s)',(ident,invoice,key,values['fingerprint'],day,cash,amount,ref)).fetchone()[0]

def receipt(conn,ident):
    row=conn.execute("""SELECT p.id,p.tagihan_id,p.asal_id,p.jenis,p.tanggal,p.akun_kas,p.akun_utang,p.jumlah,p.referensi,p.jurnal_id,p.snapshot,p.waktu,
     (SELECT z.id FROM lajur.pembayaran_pembelian z WHERE(z.perusahaan_id,z.asal_id)=(p.perusahaan_id,p.id))
     FROM lajur.pembayaran_pembelian p WHERE p.id=%s""",(ident,)).fetchone()
    return dict(zip(('id','tagihan','asal','jenis','tanggal','akun_kas','akun_utang','jumlah','referensi','jurnal','snapshot','waktu','pembalik'),row)) if row else None

def state(conn,invoice,page=1,*,include_history=True):
    if type(page) is not int or not 1<=page<=100000:raise IsianTidakValid('Halaman riwayat pembayaran tidak valid.')
    if not gate.installed(conn):return dict(paid=0,remaining=invoice['total'],history=[],has_history=False,installed=False,page=page,more=False)
    from . import supplier_money_read71 as supplier_money
    if supplier_money.installed(conn):return supplier_money.state(conn,invoice,page=page,size=list_size(),include_history=include_history)
    paid,count,originals=conn.execute("""SELECT coalesce(sum(CASE WHEN jenis='bayar' THEN jumlah::numeric ELSE -jumlah::numeric END),0),
      count(*),count(*) FILTER(WHERE jenis='bayar') FROM lajur.pembayaran_pembelian WHERE tagihan_id=%s""",(invoice['id'],)).fetchone()
    rows=[]
    if include_history and count:
        rows=conn.execute(f"""WITH roots AS(SELECT id FROM lajur.pembayaran_pembelian WHERE tagihan_id=%s AND jenis='bayar'
         ORDER BY tanggal DESC,waktu DESC,id LIMIT {list_size()} OFFSET %s)
         SELECT p.id,p.asal_id,p.jenis,p.tanggal,p.jumlah,p.akun_kas,p.snapshot->'akun_kas'->>'nama',p.jurnal_id,p.referensi,p.waktu
         FROM lajur.pembayaran_pembelian p WHERE p.id IN(SELECT id FROM roots) OR p.asal_id IN(SELECT id FROM roots)
         ORDER BY p.tanggal DESC,p.waktu DESC,p.id""",(invoice['id'],list_offset(page))).fetchall()
    return dict(paid=paid,remaining=invoice['total']-paid,history=rows,has_history=count>0,installed=True,page=page,more=originals>page*list_size())

def status(paid,total):
    return 'Lunas' if paid==total else 'Dibayar sebagian' if paid else 'Belum dibayar'

def choices(conn,q='',selected=None,page=1):
    if type(q) is not str or len(q)>160 or type(page) is not int or not 1<=page<=100000:raise IsianTidakValid('Pencarian tidak valid.')
    if selected and not purchase.persediaan.KODE_AKUN.fullmatch(selected):raise IsianTidakValid('Rekening pilihan tidak valid.')
    rows=conn.execute(KELOMPOK+""" SELECT r.kode,r.nama,r.aktif FROM lajur.rekening r WHERE r.kode IN(SELECT kode FROM kas) AND r.kode<>'1100'
     AND r.aktif AND r.saldo_normal='debit' AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode) AND ch.aktif)
     AND(strpos(lower(r.kode),lower(%s))>0 OR strpos(lower(r.nama),lower(%s))>0) ORDER BY r.kode LIMIT 41 OFFSET %s""",(q,q,(page-1)*40)).fetchall()
    chosen={r[0]:dict(value=r[0],label=r[0]+' · '+r[1]) for r in rows[:40]}
    if selected and selected not in chosen:
        row=conn.execute('SELECT kode,nama,aktif FROM lajur.rekening WHERE kode=%s',(selected,)).fetchone()
        if row:chosen[row[0]]=dict(value=row[0],label=row[0]+' · '+row[1]+(' · Diarsipkan' if not row[2] else ''))
    return dict(items=list(chosen.values()),page=page,more=len(rows)>40)
