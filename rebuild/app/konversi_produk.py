"""STANDARD conversion adapter. Database remains authoritative for quantity and cost."""
from .choice_paging import PAGE_SIZE as CHOICE_SIZE,choice_page
from decimal import Decimal
import re
from uuid import UUID
from psycopg.types.json import Jsonb
from . import saldo_awal as stock,manufaktur,produk,persediaan

Invalid=stock.IsianTidakValid
FIELDS=('csrf','company','permintaan','fingerprint','gudang','tanggal','produk','revisi_formula','jumlah_hasil','satuan_hasil','referensi')
ROW_FIELDS={'bahan':('produk','satuan','jumlah'),'biaya':('akun','nilai')}
ALL_ROW_FIELDS={**ROW_FIELDS,'samping':('produk','satuan','jumlah','nilai')}
BASE='/manufaktur/konversi'
SETTINGS=BASE+'/pengaturan'
MAX_ITEMS=20
money=stock.money
text_number=stock.text_number
today=stock.today


def scalar(data,name,*,default=None):
    parts=data.getlist(name)
    if len(parts)>1 or any(not isinstance(v,str) for v in parts) or (not parts and default is None):
        raise Invalid('Isian formulir tidak lengkap atau berulang.')
    return parts[0].strip() if parts else default


def form_values(data):
    allowed=set((*FIELDS,'aksi','label_produk','label_gudang','kontrak','dasar_alokasi'))|{prefix+'_'+key for prefix,keys in ALL_ROW_FIELDS.items() for key in keys}
    if set(data)-allowed:raise Invalid('Formulir memuat isian yang tidak dikenali.')
    result={name:scalar(data,name) for name in FIELDS}
    result['aksi']=scalar(data,'aksi',default='simpan')
    for name in ('kontrak','dasar_alokasi'):
        if name in data:result[name]=scalar(data,name)
    if result.get('kontrak') not in (None,'konversi-multioutput30-v1'):raise Invalid('Kontrak formulir tidak dikenali.')
    for name in ('label_produk','label_gudang'):
        result[name]=scalar(data,name,default='')
        if len(result[name])>480:raise Invalid('Label ringkasan terlalu panjang.')
    for prefix,keys in ALL_ROW_FIELDS.items():
        cols=[data.getlist(prefix+'_'+key) for key in keys]
        if len({len(col) for col in cols})!=1 or len(cols[0])>20 or any(not isinstance(v,str) for col in cols for v in col):
            raise Invalid('Periksa baris bahan atau biaya produksi (maksimal 20 per bagian).')
        # Preserve rows verbatim for an unsuccessful form; validation handles blanks.
        result[prefix]=[dict(zip(keys,(v.strip() for v in row),strict=True)) for row in zip(*cols)]
    if not result.get('kontrak') and (result['samping'] or result.get('dasar_alokasi')):raise Invalid('Gunakan formulir hasil samping terbaru.')
    return result


def settings_values(data):
    names=('csrf','company','permintaan','fingerprint','metode','tanggal')
    if set(data)-set((*names,'aksi')):raise Invalid('Isian pengaturan tidak dikenali.')
    result={name:scalar(data,name) for name in names}
    result['aksi']=scalar(data,'aksi',default='simpan')
    return result


def quantity(raw,*,zero=False):
    # Decimal remains exact; SQL repeats unit conversion/precision and balance checks.
    if zero:
        if not isinstance(raw,str) or not re.fullmatch(r'[0-9]{1,10}(?:[.,][0-9]{1,6})?',raw):
            raise Invalid('Jumlah memakai angka tanpa pemisah ribuan, maksimal enam desimal.')
        value=Decimal(raw.replace(',','.'))
        if not 0<=value<=10**9:raise Invalid('Jumlah harus antara nol dan satu miliar.')
        return format(value.normalize(),'f')
    return stock.quantity(raw)


def parameters(values):
    wh=stock.uuid(values['gudang'],'gudang');product=stock.uuid(values['produk'],'produk manufaktur')
    when=stock.day(values['tanggal'])
    try:revision=manufaktur.revision(values['revisi_formula'])
    except manufaktur.Invalid as exc:raise Invalid(str(exc)) from None
    if revision<=0:raise Invalid('Pilih formula yang aktif sebelum melanjutkan.')
    try:output=quantity(values['jumlah_hasil'])
    except Invalid as exc:raise Invalid('Jumlah aktual hasil utama: '+str(exc)) from None
    unit=values['satuan_hasil']
    if not produk.KODE_SATUAN.fullmatch(unit):raise Invalid('Pilih satuan hasil utama.')
    reference=values['referensi']
    if len(reference)>240 or any(ord(c)<32 or 127<=ord(c)<=159 for c in reference):raise Invalid('Referensi maksimal 240 karakter tanpa karakter kontrol.')
    if not 1<=len(values.get('bahan',[]))<=20:raise Invalid('Isi satu sampai 20 baris bahan aktual.')
    ingredients=[]
    for n,row in enumerate(values['bahan'],1):
        try:
            ident=stock.uuid(row['produk'],'barang bahan');u=row['satuan']
            if not produk.KODE_SATUAN.fullmatch(u):raise Invalid('Pilih satuan bahan.')
            ingredients.append(dict(produk=str(ident),satuan=u,jumlah=quantity(row['jumlah'],zero=True)))
        except Invalid as exc:raise Invalid('Bahan '+str(n)+': '+str(exc)) from None
    # Duplicate SKU rows are valid. SQL groups base quantities before allocating cost.
    costs=[]
    for n,row in enumerate(values.get('biaya',[]),1):
        if not any(row.values()):continue
        if not persediaan.KODE_AKUN.fullmatch(row['akun']):raise Invalid('Biaya '+str(n)+': pilih akun biaya produksi.')
        try:amount=produk.angka(row['nilai'],uang=True)*100
        except produk.IsianTidakValid as exc:raise Invalid('Biaya '+str(n)+': '+str(exc)) from None
        if amount>stock.MAX_MINOR:raise Invalid('Biaya produksi melebihi batas jurnal.')
        costs.append(dict(akun=row['akun'],nilai=int(amount)))
    if sum(r['nilai'] for r in costs)>stock.MAX_MINOR:raise Invalid('Total biaya produksi melebihi batas jurnal.')
    return wh,when,product,revision,reference,output,unit,ingredients,costs


def preview(conn,ident,values):
    if values.get('kontrak')=='konversi-multioutput30-v1':
        from . import konversi_samping
        return konversi_samping.preview(conn,ident,values)
    wh,when,product,revision,reference,output,unit,ingredients,costs=parameters(values)
    return conn.execute("""WITH x AS(SELECT lajur.snapshot_konversi29(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) s)
        SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM x""",
        (ident,wh,when,product,revision,reference,Decimal(output),unit,Jsonb(ingredients),Jsonb(costs))).fetchone()


def store(conn,ident,values):
    if values.get('kontrak')=='konversi-multioutput30-v1':
        from . import konversi_samping
        return konversi_samping.store(conn,ident,values)
    wh,when,product,revision,reference,output,unit,ingredients,costs=parameters(values)
    key=stock.uuid(values['permintaan'],'identitas permintaan');fingerprint=values['fingerprint']
    if not re.fullmatch(r'[0-9a-f]{64}',fingerprint):raise Invalid('Hitung dampak terbaru sebelum menyimpan.')
    return conn.execute('SELECT lajur.simpan_konversi29(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
        (ident,key,fingerprint,wh,when,product,revision,reference,Decimal(output),unit,Jsonb(ingredients),Jsonb(costs))).fetchone()[0]


def settings_parameters(values,*,require_today=True):
    if values['metode'] not in ('fifo','average'):raise Invalid('Pilih FIFO atau Rata-rata bergerak. Tidak ada metode yang dipilih otomatis.')
    when=stock.day(values['tanggal'])
    if require_today and when!=today():raise Invalid('Aktivasi menggunakan tanggal hari ini di Asia/Jakarta. Hitung ulang dampak jika tanggal telah berganti.')
    return values['metode'].upper(),when


def preview_settings(conn,ident,values):
    method,when=settings_parameters(values)
    return conn.execute("""WITH x AS(SELECT lajur.snapshot_kebijakan_biaya29(%s,%s,%s) s)
        SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM x""",(ident,method,when)).fetchone()


def store_settings(conn,ident,values):
    # Known successful retries remain valid after midnight; SQL checks today for new activation.
    method,when=settings_parameters(values,require_today=False)
    key=stock.uuid(values['permintaan'],'identitas permintaan');fp=values['fingerprint']
    if not re.fullmatch(r'[0-9a-f]{64}',fp):raise Invalid('Periksa dampak aktivasi terbaru sebelum menyimpan.')
    return conn.execute('SELECT lajur.simpan_kebijakan_biaya29(%s,%s,%s,%s,%s)',(ident,key,fp,method,when)).fetchone()[0]


def choices(conn,kind,q='',page=1,selected='',*,bounded=False):
    if len(q)>160 or not 1<=page<=100000:raise Invalid('Pencarian tidak valid.')
    if kind=='formula':
        from . import konversi_samping_gate
        multi=konversi_samping_gate.supported(conn)
        records=conn.execute("""SELECT p.id,p.sku,p.nama,m.revisi,m.snapshot FROM lajur.produk_manufaktur m
            JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.produk_id)
            WHERE p.aktif AND (strpos(lower(p.sku),lower(%s))>0 OR strpos(lower(p.nama),lower(%s))>0)
            ORDER BY lower(p.nama),p.id LIMIT 21 OFFSET %s""",(q,q,(page-1)*CHOICE_SIZE)).fetchall()
        exact=[]
        if selected:
            exact=conn.execute("""SELECT p.id,p.sku,p.nama,m.revisi,m.snapshot FROM lajur.produk_manufaktur m
                JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.produk_id) WHERE p.id=%s""",(stock.uuid(selected,'produk manufaktur'),)).fetchall()
        def display(row):
            i,sku,name,rev,snapshot=row
            return dict(value=str(i),label=sku+' · '+name+' · Formula v'+str(rev),version=rev,
                        blocked=bool(snapshot.get('hasil_samping',[])) and not multi)
        return choice_page([display(r) for r in records[:CHOICE_SIZE]],[display(r) for r in exact],
                           page=page,more=len(records)>CHOICE_SIZE,bounded=bounded)
    if kind=='akun':return manufaktur.accounts(conn,q,page,[selected] if selected else [],bounded=bounded)
    if kind=='barang':return manufaktur.goods(conn,q,page,[selected] if selected else [],bounded=bounded)
    if kind!='gudang':raise Invalid('Jenis pilihan tidak tersedia.')
    exact=stock.uuid(selected,'pilihan') if selected else None
    return stock.choices(conn,kind,q,[exact] if exact and kind=='barang' else exact,page,bounded=bounded)


def options(conn,values):
    result={kind:choices(conn,kind,selected=values.get(name,'')) for kind,name in [('formula','produk'),('gudang','gudang')]}
    selected=[stock.uuid(r['produk'],'barang') for r in [*(values.get('bahan',[])),*(values.get('samping',[]))] if r.get('produk')]
    result['barang']=manufaktur.goods(conn,selected=selected)
    result['akun']=manufaktur.accounts(conn,selected=[r['akun'] for r in values.get('biaya',[]) if r.get('akun')])
    return result


def formula(conn,ident):
    row=conn.execute("""SELECT m.revisi,m.snapshot,a.payload,p.aktif FROM lajur.produk_manufaktur m
        JOIN lajur.audit_produk_manufaktur a ON(a.perusahaan_id,a.produk_id,a.revisi)=(m.perusahaan_id,m.produk_id,m.revisi)
        JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.produk_id) WHERE m.produk_id=%s""",(ident,)).fetchone()
    if not row or not row[3]:raise Invalid('Produk manufaktur aktif tidak tersedia di perusahaan ini.')
    version,snapshot,payload,_=row
    from . import konversi_samping_gate
    multi=konversi_samping_gate.supported(conn)
    blocked=bool(payload['formula']['hasil_samping']) and not multi
    raw=payload['formula']
    values=dict(produk=str(ident),revisi_formula=str(version),jumlah_hasil='' if raw['jumlah_hasil'] is None else raw['jumlah_hasil'],satuan_hasil=raw['satuan_hasil'],
        bahan=[dict(r,jumlah='' if r['jumlah'] is None else r['jumlah']) for r in raw['bahan']],biaya=[])
    if multi:
        sides=[];seen={}
        for side_raw,snap in zip(raw['hasil_samping'],snapshot['hasil_samping'],strict=True):
            key=side_raw['produk']
            if key in seen:
                item=seen[key]
                item['jumlah']='' if item['jumlah']=='' or snap['jumlah_dasar'] is None else format(Decimal(item['jumlah'])+Decimal(snap['jumlah_dasar']),'f')
            else:
                item=dict(produk=key,satuan=snap['dasar'],jumlah='' if snap['jumlah_dasar'] is None else snap['jumlah_dasar'],nilai='');seen[key]=item;sides.append(item)
        values.update(kontrak='konversi-multioutput30-v1',dasar_alokasi='',samping=sides)
    opts=options(conn,dict(values,gudang=''))
    return dict(version=version,snapshot=snapshot,values=values,multi=multi,choices={k:v['items'] for k,v in opts.items()},blocked=blocked,
        planned=[dict(akun=r['akun'],nama=r['nama'],nilai_rupiah=format(Decimal(r['nilai'])/100,'f')) for r in snapshot['biaya']],
        reason='Formula ini memiliki hasil samping. Konversi dengan alokasi hasil samping belum tersedia; gunakan formula tanpa hasil samping.' if blocked else '')


def source(conn,ident):
    row=conn.execute('SELECT id,nomor,tanggal,gudang_id,produk_id,revisi_formula,referensi,snapshot,jurnal_id,waktu,payload FROM lajur.konversi_produk WHERE id=%s',(ident,)).fetchone()
    return dict(zip(('id','nomor','tanggal','gudang','produk','revisi','referensi','snapshot','jurnal','waktu','payload'),row,strict=True)) if row else None


def receipt(conn,key,actor):
    return conn.execute('SELECT id FROM lajur.konversi_produk WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)).fetchone()
