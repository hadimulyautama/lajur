"""Exact opening inputs and stock readers. No cost formula or inferred valuation."""
from .choice_paging import PAGE_SIZE as CHOICE_SIZE,choice_page
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from .list_paging import sql as list_sql,controls as list_controls
from datetime import date,datetime
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo
import re
from . import persediaan

MAX_MINOR=100_000_000_000_000
MAX_ITEMS=20
ITEM_FIELDS=('produk','satuan','jumlah','nilai')
FIELDS=('csrf','company','permintaan','asal','gudang','tanggal','ekuitas','referensi','fingerprint')
OPTIONAL=('aksi',)


class IsianTidakValid(ValueError):pass


def today():return datetime.now(ZoneInfo('Asia/Jakarta')).date()


def text_number(value):
    if value is None:return '—'
    raw=format(Decimal(str(value)),'f')
    return (raw.rstrip('0').rstrip('.') if '.' in raw else raw).replace('.',',')


def money(value):
    """Integer minor units, including unlimited report totals; never float."""
    n=int(value);sign='−' if n<0 else '';whole,minor=divmod(abs(n),100)
    return sign+'Rp '+format(whole,',').replace(',','.')+(','+str(minor).zfill(2) if minor else '')


def quantity(value):
    raw=value.strip().replace(',','.')
    if not re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,6})?',raw) or not 0<Decimal(raw)<=10**9:
        raise IsianTidakValid('Jumlah harus positif, maksimal satu miliar dan enam desimal, tanpa pemisah ribuan.')
    return format(Decimal(raw).normalize(),'f')


def amount(value):
    raw=value.strip().replace(',','.')
    if not re.fullmatch(r'[0-9]{1,13}(?:\.[0-9]{1,2})?',raw):
        raise IsianTidakValid('Nilai adalah total Rupiah dengan maksimal dua desimal, tanpa pemisah ribuan.')
    minor=int(Decimal(raw)*100)
    if not 1<=minor<=MAX_MINOR:
        raise IsianTidakValid('Nilai persediaan harus lebih dari nol dan dalam batas jurnal. Saldo kuantitas tanpa nilai belum didukung.')
    return minor


def day(value):
    if not re.fullmatch(r'[0-9]{2}-[0-9]{2}-[0-9]{4}',value):
        raise IsianTidakValid('Gunakan tanggal DD-MM-YYYY.')
    try:
        d,m,y=map(int,value.split('-'));return date(y,m,d)
    except ValueError:raise IsianTidakValid('Tanggal pembukaan tidak valid.') from None


def uuid(value,label):
    try:return UUID(value)
    except (ValueError,TypeError,AttributeError):raise IsianTidakValid('Pilih '+label+'.') from None


def form_values(data):
    from .isian_persediaan import baca_form
    return baca_form(data,FIELDS,ITEM_FIELDS,MAX_ITEMS,IsianTidakValid)


def parameters(values):
    warehouse=uuid(values['gudang'],'gudang');original=uuid(values['asal'],'sumber koreksi') if values['asal'] else None
    when=day(values['tanggal']);equity=values['ekuitas'];ref=values['referensi']
    if not persediaan.KODE_AKUN.fullmatch(equity):raise IsianTidakValid('Pilih kode akun ekuitas pembukaan.')
    if len(ref)>240 or any(ord(c)<32 or ord(c)==127 for c in ref):raise IsianTidakValid('Referensi maksimal 240 karakter tanpa karakter kontrol.')
    return original,warehouse,when,equity,ref,item_parameters(values['items'])


def item_parameters(rows):
    """Shared bounded inventory input values, without opening or purchase posting."""
    items=[];seen=set();total=0
    for index,row in enumerate(rows,1):
        try:
            product=uuid(row['produk'],'barang');unit=row['satuan']
            if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,23}',unit):raise IsianTidakValid('Pilih satuan input.')
            if product in seen:raise IsianTidakValid('Barang yang sama hanya boleh satu baris per gudang.')
            q=quantity(row['jumlah']);value=amount(row['nilai']);total+=value;seen.add(product)
            items.append(dict(produk=str(product),satuan=unit,jumlah=q,nilai=value))
        except IsianTidakValid as exc:raise IsianTidakValid(f'Barang {index}: {exc}') from None
    if total>MAX_MINOR:raise IsianTidakValid('Total dokumen melebihi batas jurnal Rp1.000.000.000.000,00.')
    return items


def source(conn,ident):
    row=conn.execute('''SELECT id,akar_id,asal_id,versi,nomor,gudang_id,tanggal,referensi,akun_ekuitas,total,jurnal_id,pembalik_id,
      permintaan_id,pengguna_id,snapshot,waktu,
      (SELECT z.id FROM lajur.saldo_awal_stok z WHERE z.akar_id=h.akar_id ORDER BY z.versi DESC LIMIT 1)
      FROM lajur.saldo_awal_stok h WHERE h.id=%s''',(ident,)).fetchone()
    if not row:return None
    return dict(zip(('id','akar','asal','versi','nomor','gudang','tanggal','referensi','ekuitas','total','jurnal','pembalik','permintaan','pengguna','snapshot','waktu','terbaru'),row,strict=True))


def source_values(row,request_key,company,csrf):
    snap=row['snapshot']
    return dict(csrf=csrf,company=str(company),permintaan=str(request_key),asal=str(row['id']),gudang=str(row['gudang']),
        tanggal=row['tanggal'].strftime('%d-%m-%Y'),ekuitas=row['ekuitas'],referensi=row['referensi'],fingerprint='',
        items=[dict(produk=i['produk'],satuan=i['satuan'],jumlah=str(i['jumlah']).replace('.',','),
                    nilai=format(Decimal(i['nilai'])/100,'f').replace('.',',')) for i in snap['item']])


def choices(conn,kind,q='',selected=None,page=1,*,include_archived=False,for_sale=False,bounded=False):
    if kind not in ('gudang','barang','ekuitas') or len(q)>160 or not 1<=page<=100000:raise IsianTidakValid('Pencarian tidak valid.')
    offset=(page-1)*CHOICE_SIZE
    if kind=='gudang':
        rows=conn.execute('''SELECT id,kode,nama,lokasi_fisik,aktif FROM lajur.gudang
          WHERE (%s OR aktif) AND(strpos(lower(kode),lower(%s))>0 OR strpos(lower(nama),lower(%s))>0 OR strpos(lower(lokasi_fisik),lower(%s))>0)
          ORDER BY lower(nama),id LIMIT 21 OFFSET %s''',(include_archived,q,q,q,offset)).fetchall()
        exact=conn.execute('SELECT id,kode,nama,lokasi_fisik,aktif FROM lajur.gudang WHERE id=%s',(selected,)).fetchall() if selected else []
        def display(r):return dict(value=str(r[0]),label=r[1]+' · '+r[2]+(' · Diarsipkan' if not r[4] else ''),location=r[3])
    elif kind=='ekuitas':
        rows=conn.execute('''SELECT r.kode,r.nama,r.aktif FROM lajur.rekening r WHERE r.aktif AND r.kategori='ekuitas' AND r.saldo_normal='kredit'
          AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=r.perusahaan_id AND c.induk_kode=r.kode AND c.aktif)
          AND(strpos(lower(r.kode),lower(%s))>0 OR strpos(lower(r.nama),lower(%s))>0) ORDER BY r.kode LIMIT 21 OFFSET %s''',(q,q,offset)).fetchall()
        exact=conn.execute('SELECT kode,nama,aktif FROM lajur.rekening WHERE kode=%s',(selected,)).fetchall() if selected else []
        def display(r):return dict(value=r[0],label=r[0]+' · '+r[1]+(' · Diarsipkan' if not r[2] else ''))
    else:
        base='''SELECT p.id,p.sku,p.nama,p.dasar,p.aktif,s.aktif,s.akun_persediaan,a.nama FROM lajur.produk p
          JOIN lajur.profil_persediaan s ON(s.perusahaan_id,s.produk_id)=(p.perusahaan_id,p.id)
          JOIN lajur.rekening a ON(a.perusahaan_id,a.kode)=(s.perusahaan_id,s.akun_persediaan)'''
        rows=conn.execute(base+''' WHERE (%s OR(p.aktif AND s.aktif)) AND p.jenis='barang' AND(NOT %s OR p.dijual)
          AND(strpos(lower(p.sku),lower(%s))>0 OR strpos(lower(p.nama),lower(%s))>0)
          ORDER BY lower(p.nama),p.id LIMIT 21 OFFSET %s''',(include_archived,for_sale,q,q,offset)).fetchall()
        selected_ids=list(selected) if isinstance(selected,(list,tuple)) else [selected] if selected else []
        exact=conn.execute(base+' WHERE p.id=ANY(%s::uuid[])',(selected_ids,)).fetchall() if selected_ids else []
        units={}
        for pid,code,name,rs,rd in conn.execute('''SELECT k.produk_id,k.satuan,u.nama,k.qty_satuan,k.qty_dasar FROM lajur.konversi_satuan k
          JOIN lajur.satuan u ON(u.perusahaan_id,u.kode)=(k.perusahaan_id,k.satuan) WHERE k.produk_id=ANY(%s::uuid[]) ORDER BY k.produk_id,k.satuan''',
          ([r[0] for r in [*rows[:CHOICE_SIZE],*exact]],)).fetchall():
            units.setdefault(pid,[]).append((code,name,rs,rd))
        def display(r):
            ratios=units.get(r[0],[])
            return dict(value=str(r[0]),label=r[1]+' · '+r[2]+' · '+r[3]+(' · Diarsipkan' if not(r[4] and r[5]) else ''),
                base=r[3],asset=r[6]+' · '+r[7],units=[dict(code=r[3],label=r[3],rs='1',rd='1'),
                 *(dict(code=c,label=c+' · '+n,rs=str(rs),rd=str(rd)) for c,n,rs,rd in ratios)])
    more=len(rows)>CHOICE_SIZE
    return choice_page([display(r) for r in rows[:CHOICE_SIZE]],[display(r) for r in exact],
                       page=page,more=more,bounded=bounded)


def preview(conn,ident,values):
    from psycopg.types.json import Jsonb
    original,warehouse,when,equity,ref,items=parameters(values)
    row=conn.execute('''WITH x AS(SELECT lajur.snapshot_saldo_awal(%s,%s,%s,%s,%s,%s,%s) s)
      SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM x''',(ident,original,warehouse,when,equity,ref,Jsonb(items))).fetchone()
    return row


def store(conn,ident,values):
    from psycopg.types.json import Jsonb
    original,warehouse,when,equity,ref,items=parameters(values)
    key=uuid(values['permintaan'],'identitas request');fp=values['fingerprint']
    if not re.fullmatch('[0-9a-f]{64}',fp):raise IsianTidakValid('Hitung dampak terbaru sebelum menyimpan.')
    return conn.execute('SELECT lajur.simpan_saldo_awal(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
        (ident,original,key,fp,warehouse,when,equity,ref,Jsonb(items))).fetchone()[0]


def reconciliation(conn,cutoff):
    return conn.execute('''WITH accounts AS(
      SELECT perusahaan_id,akun_persediaan kode FROM lajur.profil_persediaan UNION SELECT perusahaan_id,akun_persediaan FROM lajur.item_saldo_awal_stok),
      stock AS(SELECT perusahaan_id,akun_persediaan kode,sum(perubahan_nilai) nilai FROM lajur.peristiwa_stok WHERE tanggal<=%s GROUP BY perusahaan_id,akun_persediaan),
      gl AS(SELECT b.perusahaan_id,b.akun kode,sum(b.debit::numeric-b.kredit::numeric) nilai FROM lajur.baris_jurnal b
        JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id) WHERE j.tanggal<=%s GROUP BY b.perusahaan_id,b.akun)
      SELECT a.kode,r.nama,coalesce(s.nilai,0),coalesce(g.nilai,0),coalesce(g.nilai,0)-coalesce(s.nilai,0)
      FROM accounts a JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(a.perusahaan_id,a.kode)
      LEFT JOIN stock s ON(s.perusahaan_id,s.kode)=(a.perusahaan_id,a.kode) LEFT JOIN gl g ON(g.perusahaan_id,g.kode)=(a.perusahaan_id,a.kode) ORDER BY a.kode''',(cutoff,cutoff)).fetchall()


def stock_summary(conn,cutoff,warehouse=None,product=None,*,page=None):
    number=list_page('saldo_page')if page is None else page
    if type(number)is not int or not 1<=number<=100000:raise IsianTidakValid('Halaman stok tidak valid.')
    return conn.execute(history_sql('''SELECT e.gudang_id,g.kode,g.nama,e.produk_id,p.sku,p.nama,p.dasar,sum(e.perubahan_jumlah),sum(e.perubahan_nilai)
      FROM lajur.peristiwa_stok e JOIN lajur.gudang g ON(g.perusahaan_id,g.id)=(e.perusahaan_id,e.gudang_id)
      JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(e.perusahaan_id,e.produk_id)
      WHERE e.tanggal<=%s AND(%s::uuid IS NULL OR e.gudang_id=%s) AND(%s::uuid IS NULL OR e.produk_id=%s)
      GROUP BY e.gudang_id,g.kode,g.nama,e.produk_id,p.sku,p.nama,p.dasar ORDER BY lower(g.nama),lower(p.nama),e.gudang_id,e.produk_id
      LIMIT 201''','saldo_page'),(cutoff,warehouse,warehouse,product,product,list_offset(number))).fetchall()


def card(conn,cutoff,warehouse=None,product=None,page=1):
    # The caller holds one read-only RR snapshot for rows, balances and controls.
    physical=conn.execute("SELECT to_regclass('lajur.transfer_stok') IS NOT NULL").fetchone()==(True,)
    order="tanggal,kelas_urutan,CASE WHEN kelas_urutan=0 THEN urutan_efektif::bigint ELSE ordinal_fisik END,urutan_efektif" if physical else 'tanggal,urutan_efektif'
    listing="tanggal DESC,kelas_urutan DESC,CASE WHEN kelas_urutan=0 THEN urutan_efektif::bigint ELSE ordinal_fisik END DESC,urutan_efektif DESC,produk_id,gudang_id" if physical else 'tanggal DESC,nomor DESC,urutan_efektif DESC,produk_id'
    link="CASE WHEN kelas_urutan=1 THEN akar_id ELSE dokumen_id END" if physical else 'dokumen_id'
    from . import pembelian_gate
    purchases=pembelian_gate.installed(conn)
    if purchases:link="CASE WHEN modul_fisik='pembelian' THEN dokumen_id WHEN kelas_urutan=1 THEN akar_id ELSE dokumen_id END"
    event_key="jsonb_build_array("+("modul_fisik" if purchases else "''::text")+",dokumen_id,produk_id,gudang_id,jenis,urutan_efektif,"+("kelas_urutan,ordinal_fisik" if physical else "0::smallint,0::bigint")+")::text"
    summary=stock_summary(conn,cutoff,warehouse,product)
    events=conn.execute(list_sql(f'''WITH e AS(SELECT *,sum(perubahan_jumlah) OVER(PARTITION BY gudang_id,produk_id ORDER BY {order} ROWS UNBOUNDED PRECEDING) saldo_jumlah,
      sum(perubahan_nilai) OVER(PARTITION BY gudang_id,produk_id ORDER BY {order} ROWS UNBOUNDED PRECEDING) saldo_nilai
      FROM lajur.peristiwa_stok WHERE tanggal<=%s AND(%s::uuid IS NULL OR gudang_id=%s) AND(%s::uuid IS NULL OR produk_id=%s))
      SELECT tanggal,nomor,versi,jenis,{link},jurnal_id,perubahan_jumlah,perubahan_nilai,saldo_jumlah,saldo_nilai,snapshot,gudang_snapshot,{event_key} AS event_key
      FROM e ORDER BY {listing} LIMIT 51 OFFSET %s'''),
      (cutoff,warehouse,warehouse,product,product,list_offset(page))).fetchall()
    mismatch=conn.execute('''WITH s AS(SELECT jurnal_id,akun_persediaan akun,sum(perubahan_nilai) nilai FROM lajur.peristiwa_stok WHERE tanggal<=%s AND jenis IN('awal','balik','ganti') GROUP BY jurnal_id,akun_persediaan),
      g AS(SELECT b.jurnal_id,b.akun,sum(b.debit::numeric-b.kredit::numeric) nilai FROM lajur.baris_jurnal b GROUP BY b.jurnal_id,b.akun)
      SELECT count(*) FROM s LEFT JOIN g ON(g.jurnal_id,g.akun)=(s.jurnal_id,s.akun) WHERE s.nilai IS DISTINCT FROM g.nilai''',(cutoff,)).fetchone()[0]
    if purchases:
        mismatch+=conn.execute('''WITH s AS(SELECT jurnal_id,akun_persediaan akun,sum(perubahan_nilai)nilai FROM lajur.peristiwa_stok WHERE tanggal<=%s AND modul_fisik='pembelian' GROUP BY jurnal_id,akun_persediaan),
          g AS(SELECT jurnal_id,akun,sum(debit::numeric-kredit::numeric)nilai FROM lajur.baris_jurnal GROUP BY jurnal_id,akun)
          SELECT count(*) FROM s LEFT JOIN g USING(jurnal_id,akun) WHERE s.nilai IS DISTINCT FROM g.nilai''',(cutoff,)).fetchone()[0]
    from . import konversi_gate
    if konversi_gate.installed(conn):
        mismatch+=conn.execute("""WITH expected AS(
          SELECT h.id journal,i.akun_persediaan akun,sum(i.nilai::numeric*CASE WHEN i.jenis='bahan' THEN -1 ELSE 1 END)v
          FROM lajur.konversi_produk h JOIN lajur.item_konversi_produk i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
          WHERE h.tanggal<=%s GROUP BY h.id,i.akun_persediaan),gl AS(
          SELECT jurnal_id journal,akun,sum(debit::numeric-kredit::numeric)v FROM lajur.baris_jurnal GROUP BY jurnal_id,akun)
          SELECT count(*) FROM expected LEFT JOIN gl USING(journal,akun) WHERE expected.v<>coalesce(gl.v,0)""",(cutoff,)).fetchone()[0]
    from . import konversi_koreksi_gate
    if konversi_koreksi_gate.installed(conn):
        mismatch+=conn.execute("""WITH expected AS(
          SELECT h.jurnal_id journal,i.akun_persediaan akun,sum(i.nilai::numeric*CASE WHEN i.jenis='bahan' THEN 1 ELSE -1 END)v
          FROM lajur.koreksi_konversi_produk h JOIN lajur.konversi_produk s ON(s.perusahaan_id,s.id)=(h.perusahaan_id,h.asal_id)
          JOIN lajur.item_konversi_produk i ON(i.perusahaan_id,i.dokumen_id)=(s.perusahaan_id,s.id)
          WHERE s.tanggal<=%s GROUP BY h.id,h.jurnal_id,i.akun_persediaan),gl AS(
          SELECT jurnal_id journal,akun,sum(debit::numeric-kredit::numeric)v FROM lajur.baris_jurnal GROUP BY jurnal_id,akun)
          SELECT count(*) FROM expected LEFT JOIN gl USING(journal,akun) WHERE expected.v<>coalesce(gl.v,0)""",(cutoff,)).fetchone()[0]
    from . import penjualan_barang_gate
    if penjualan_barang_gate.installed(conn):
        mismatch+=conn.execute('''WITH expected AS(SELECT h.jurnal_id,i.akun_persediaan akun,-sum(i.hpp::numeric)v
          FROM lajur.faktur_barang_stok h JOIN lajur.item_faktur_barang_stok i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
          WHERE h.tanggal<=%s GROUP BY h.jurnal_id,i.akun_persediaan),gl AS(SELECT jurnal_id,akun,sum(debit::numeric-kredit::numeric)v FROM lajur.baris_jurnal GROUP BY jurnal_id,akun)
          SELECT count(*) FROM expected LEFT JOIN gl USING(jurnal_id,akun) WHERE expected.v<>coalesce(gl.v,0)''',(cutoff,)).fetchone()[0]
    if physical:
        from .transfer import integrity
        mismatch+=integrity(conn,cutoff)
    return summary,events,reconciliation(conn,cutoff),mismatch
