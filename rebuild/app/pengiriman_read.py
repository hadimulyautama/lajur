"""Bounded delivery reads; fulfilment and AR share one read-only RR snapshot."""
from decimal import Decimal,InvalidOperation
from uuid import UUID
import psycopg
from psycopg.types.json import Jsonb
from . import pengiriman as domain
from .list_paging import size,offset
LATEST=""" FROM lajur.versi_pengiriman46 v JOIN lajur.pengiriman46 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)
 WHERE NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(v.perusahaan_id,v.akar_id)AND n.revisi>v.revisi)"""
FIELDS='v.akar_id,r.nomor,v.revisi,v.aksi,v.tanggal,v.jumlah,v.nilai,v.hpp,v.referensi,v.snapshot,v.jurnal_id,v.pembalik_id,v.pengguna_id,v.waktu,v.pesanan_id,v.basis_order,v.id'
KEYS=('id','nomor','revisi','aksi','tanggal','jumlah','total','total_hpp','referensi','snapshot','jurnal_id','pembalik_id','pengguna_id','waktu','pesanan_id','order_revisi','versi_id')
def _record(row):return dict(zip(KEYS,row,strict=True))if row else None

def source(conn,ident):return _record(conn.execute('SELECT '+FIELDS+LATEST+' AND v.akar_id=%s',(ident,)).fetchone())
def version(conn,ident,rev):
    return _record(conn.execute('SELECT '+FIELDS+' FROM lajur.versi_pengiriman46 v JOIN lajur.pengiriman46 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)WHERE v.akar_id=%s AND v.revisi=%s',(ident,rev)).fetchone())

def listing(conn,page,query='',status=''):
    if type(query)is not str or len(query)>160 or status not in ('','tercatat','dihapus'):
        raise domain.Invalid('filter','Filter Pengiriman tidak sah.')
    return [_record(row)for row in conn.execute('SELECT '+FIELDS+LATEST+"""
 AND (%s='' OR (%s='dihapus' AND v.aksi='hapus') OR (%s='tercatat' AND v.aksi<>'hapus'))
 AND (%s<>'' OR v.aksi<>'hapus')
 AND (strpos(lower(r.nomor),lower(%s))>0 OR strpos(lower(v.snapshot->'pesanan'->>'nomor'),lower(%s))>0 OR strpos(lower(v.referensi),lower(%s))>0 OR strpos(lower(v.snapshot->'pesanan'->'pelanggan'->>'nama'),lower(%s))>0)
 ORDER BY v.tanggal DESC,r.tahun DESC,r.urutan DESC LIMIT %s OFFSET %s""",
        (status,status,status,status,query,query,query,query,size()+1,offset(page))).fetchall()]

def history(conn,ident,page=1):
    return [_record(row)for row in conn.execute('SELECT '+FIELDS+' FROM lajur.versi_pengiriman46 v JOIN lajur.pengiriman46 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)WHERE v.akar_id=%s ORDER BY v.revisi DESC LIMIT %s OFFSET %s',(ident,size()+1,offset(page))).fetchall()]

def receipt(conn,order,key,actor):
    row=conn.execute('SELECT akar_id,id,revisi,payload FROM lajur.versi_pengiriman46 WHERE pesanan_id=%s AND permintaan_id=%s AND pengguna_id=%s',(order,key,actor)).fetchone()
    return dict(zip(('id','event','revisi','payload'),row,strict=True))if row else None

def position(conn,order,cutoff=None):
    """Gross unbilled rights and advances stay distinct; never allocate DP on read."""
    from . import penjualan47_gate as successor
    if successor.installed(conn):
        # Invoice allocation and modern advances make the legacy gross sums
        # incomplete. Do not label them as a current/cutoff contract position.
        return dict(available=False,reason='Ringkasan gabungan piutang belum ditagih dan DP tersedia belum dimuat untuk paket Penjualan ini. Periksa detail tagihan dan riwayat DP; angka lama tidak ditampilkan sebagai saldo saat ini.')
    right=conn.execute('SELECT coalesce(sum(v.nilai::numeric),0)'+LATEST+' AND v.pesanan_id=%s AND (%s::date IS NULL OR v.tanggal<=%s::date)',(order,cutoff,cutoff)).fetchone()[0]
    from .dp_pemesanan_read import LATEST as dp_latest
    advance=conn.execute('SELECT coalesce(sum(v.jumlah_minor),0)'+dp_latest+' AND v.pesanan_id=%s AND (%s::date IS NULL OR v.tanggal<=%s::date)',(order,cutoff,cutoff)).fetchone()[0]
    return dict(belum_ditagih_minor=right,dp_minor=advance,neto_minor=right-advance)

def fulfilment(conn,order):
    rows=conn.execute('SELECT v.item_id,sum(v.jumlah)'+LATEST+' AND v.pesanan_id=%s GROUP BY v.item_id',(order,)).fetchall()
    return {str(key):amount for key,amount in rows}


def tax_successor_ready(conn):
    """Never infer VAT support from table presence, a request or an old gate."""
    from . import penjualan47_gate as successor
    return successor.configured()and successor.installed(conn)and successor.ready(conn)


def invoice_action(conn,record):
    """Resolve invoice availability from canonical remaining quota, read-only.

    The source UUID is the exact version of this shipment, never its root. A
    rejected read is contained in a savepoint so the detail remains readable.
    """
    state=dict(can_create_invoice=False,create_invoice_blocked_reason='',create_invoice_version=None,invoice_quantity_remaining=None)
    if record.get('historical'):
        state['create_invoice_blocked_reason']='Versi historis hanya dapat dibaca. Buka Pengiriman terkini untuk membuat tagihan.'
    elif record.get('aksi')=='hapus':
        state['create_invoice_blocked_reason']='Pengiriman sudah dihapus; tidak dapat digunakan untuk membuat tagihan.'
    elif not tax_successor_ready(conn):
        state['create_invoice_blocked_reason']='Pembuatan tagihan dari Pengiriman belum aktif atau paket Penjualan belum siap.'
    else:
        try:
            version=UUID(str(record.get('versi_id')))
            from . import penjualan47_api as api
            with conn.transaction():
                details=api.request(conn,'rincian_sumber_tagihan53',dict(ids=[version]))
                rows=details.get('pengiriman')if isinstance(details,dict)else None
                if not isinstance(rows,list)or len(rows)!=1:
                    raise domain.Invalid('sumber','Rincian sumber penagihan belum lengkap.')
                source=rows[0]
                if not isinstance(source,dict)or UUID(str(source.get('id')))!=version or UUID(str(source.get('akar')))!=UUID(str(record['id'])):
                    raise domain.Invalid('sumber','Versi sumber penagihan tidak cocok dengan Pengiriman ini.')
                remaining=Decimal(str(source.get('jumlah_tersisa')))
                if not remaining.is_finite()or remaining<=0:
                    raise domain.Invalid('sumber','Pengiriman ini sudah ditagih seluruhnya.')
                state.update(can_create_invoice=True,create_invoice_version=str(version),
                             invoice_quantity_remaining=str(remaining))
        except(psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows)as exc:
            state['create_invoice_blocked_reason']=exc.diag.message_primary or'Pengiriman ini belum dapat ditagih; periksa versi dan sisa penagihannya.'
        except(domain.Invalid,ValueError,TypeError,AttributeError,InvalidOperation)as exc:
            state['create_invoice_blocked_reason']=str(exc)if isinstance(exc,domain.Invalid)else'Identitas atau sisa penagihan Pengiriman belum dapat diverifikasi.'
        except psycopg.Error:
            state['create_invoice_blocked_reason']='Sisa penagihan belum dapat diperiksa. Riwayat Pengiriman tetap tersedia; coba muat ulang.'
    record.update(state)
    return record

def decorate_order(conn,record,page=1):
    record['fulfilment']=fulfilment(conn,record['id'])
    rows=conn.execute('SELECT '+FIELDS+LATEST+' AND v.pesanan_id=%s ORDER BY r.tahun DESC,r.urutan DESC LIMIT %s OFFSET %s',(record['id'],size()+1,offset(page))).fetchall()
    deliveries=[_record(row)for row in rows]
    for row in deliveries:row['status']='Dihapus'if row['aksi']=='hapus'else'Diserahkan'
    record['pengiriman']=deliveries[:size()];record['pengiriman_more']=len(deliveries)>size()
    record['shipment_position']=position(conn,record['id'])
    from . import pengiriman_gate as gate
    remaining=any(Decimal(line['jumlah'])>Decimal(record['fulfilment'].get(line['id'],0))for line in record['snapshot']['isian']['item'])
    supported=tax_successor_ready(conn)
    record['shipping_tax_supported']=supported
    record['can_ship']=gate.enabled()and record['status']!='dihapus'and not domain.tax_blocked(record,successor_ready=supported)and remaining
    exists=conn.execute('SELECT EXISTS(SELECT FROM lajur.pengiriman46 WHERE pesanan_id=%s)',(record['id'],)).fetchone()[0]
    if exists:
        reason='Pesanan sudah memiliki riwayat Pengiriman. Isian sumber dibekukan agar barang, jumlah, harga, pelanggan dan jejak penyerahan tidak berubah. Koreksi dari detail Pengiriman yang memenuhi syarat.'
        record['blocked_reason']=reason;record['delete_blocked_reason']=reason
    if not remaining and record['status']!='dihapus':record['fulfilment_status']='Selesai dikirim'
    elif any(Decimal(v)>0 for v in record['fulfilment'].values()):record['fulfilment_status']='Dikirim sebagian'
    else:record['fulfilment_status']='Belum dikirim'
    return record

def options(conn,order,values=None):
    values=values or{};raw=values.get('raw')or{};counts=fulfilment(conn,order['id']);items=[]
    old=None
    if int(values.get('revisi','0')):
        # The editor may replace its own effective quantity, never another root.
        ident=values.get('id')
        if ident:old=source(conn,ident)
    for row in order['snapshot']['item']:
        master=row['master'];source_raw=next(r for r in order['snapshot']['isian']['item']if r['id']==row['id'])
        shipped=Decimal(counts.get(row['id'],0))
        if old and old['aksi']!='hapus'and old['snapshot']['isian']['item']==row['id']:shipped-=Decimal(old['jumlah'])
        remaining=Decimal(source_raw['jumlah'])-shipped
        data=dict(master,id=row['id'],dipesan=source_raw['jumlah'],sudah_dikirim=str(shipped),sisa=str(remaining),sisa_sebelum=str(remaining),harga=source_raw['harga'],neto_minor=row.get('neto_minor'))
        items.append(dict(value=row['id'],label=(master.get('sku','')+' · '+master['nama']+' · '+str(remaining)+' '+master['satuan']+' tersisa'),data=data))
    rows=conn.execute("SELECT id,kode,nama FROM lajur.gudang WHERE aktif ORDER BY kode,id LIMIT 5001").fetchall()
    accounts=conn.execute("""WITH RECURSIVE family(kode)AS(SELECT '1200'::text UNION SELECT r.kode FROM lajur.rekening r JOIN family f ON f.kode=r.induk_kode WHERE r.kategori='aset')
 SELECT r.kode,r.nama,r.kategori,r.saldo_normal,r.kode IN(SELECT kode FROM family)
 FROM lajur.rekening r WHERE r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(r.perusahaan_id,r.kode)AND c.aktif)
 AND NOT EXISTS(SELECT FROM lajur.profil_persediaan i WHERE i.akun_persediaan=r.kode)
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_stok i WHERE i.akun_persediaan=r.kode)
 ORDER BY r.kode LIMIT 5001""").fetchall()
    if len(rows)>5000 or len(accounts)>5000:raise domain.Invalid('gudang','Daftar pilihan terlalu besar; pencarian diperlukan sebelum Pengiriman dapat dicatat.')
    return dict(item=items,gudang=[dict(value=str(i),label=c+' · '+n)for i,c,n in rows],
        belum_tagih=[dict(value=c,label=c+' · '+n)for c,n,cat,normal,ar in accounts if ar and cat=='aset'and normal=='debit'],
        pendapatan=[dict(value=c,label=c+' · '+n)for c,n,cat,normal,ar in accounts if cat=='pendapatan'and normal=='kredit'])

def editable(conn,record):
    if record['aksi']=='hapus':return 'Pengiriman sudah dihapus; riwayat tetap tersedia.'
    tax=(record.get('snapshot')or{}).get('pajak47')
    if isinstance(tax,dict)and tax.get('pajak')is not None and not tax_successor_ready(conn):
        return 'Ubah dan Hapus Pengiriman berpajak dijeda sampai paket Penjualan terverifikasi dan aktif. Riwayat serta jurnal asal tetap dapat dibaca.'
    try:
        with conn.transaction():
            conn.execute("SELECT lajur.pratinjau_pengiriman46(%s,(SELECT max(revisi)FROM lajur.versi_pemesanan44 WHERE akar_id=%s),%s,%s,'ubah',%s)",
                (record['pesanan_id'],record['pesanan_id'],record['id'],record['revisi'],Jsonb(record['snapshot']['isian']))).fetchone()
    except(psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows)as exc:
        return exc.diag.message_primary or'Pengiriman belum dapat diubah atau dihapus pada keadaan sekarang.'
    return ''

def journal_names(conn,records):
    from .nomor_jurnal import labels
    names=labels(conn,[r[k]for r in records for k in('jurnal_id','pembalik_id')if r.get(k)])
    for r in records:
        for k in('jurnal_id','pembalik_id'):
            if r.get(k):r[k+'_nomor']=names.get(r[k],'Jurnal')
