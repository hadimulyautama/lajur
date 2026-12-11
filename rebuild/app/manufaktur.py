"""Standalone product/formula contracts. Master changes never post stock or books."""
from .choice_paging import PAGE_SIZE as CHOICE_SIZE,choice_page
from decimal import Decimal
import re
from uuid import UUID
from . import produk,produk_persediaan

Invalid=produk.IsianTidakValid
FORMULA_FIELDS=('formula_jumlah','formula_satuan','formula_catatan','permintaan','revisi_formula')
ROWS={'bahan':('produk','jumlah','satuan'),'samping':('produk','jumlah','satuan'),'biaya':('akun','nilai')}
ALLOWED=set(produk.KOLOM)|{'dijual','dibeli','satuan_alt','qty_satuan','qty_dasar','csrf','company','revisi'}|set(FORMULA_FIELDS)|set(produk_persediaan.FIELDS)|{prefix+'_'+col for prefix,cols in ROWS.items() for col in cols}


def single(data,name,default=''):
    values=data.getlist(name)
    if len(values)>1 or any(not isinstance(v,str) for v in values):raise Invalid('Isian formulir ganda atau tidak valid.')
    return values[0].strip() if values else default


def form_values(data):
    if set(data)-ALLOWED:raise Invalid('Formulir memuat isian yang tidak dikenali.')
    for name in ('csrf','company','revisi'):single(data,name)
    values=produk.form_values(data)
    values.update({name:single(data,name) for name in FORMULA_FIELDS})
    for prefix,cols in ROWS.items():
        columns=[data.getlist(prefix+'_'+col) for col in cols]
        if len({len(c) for c in columns})!=1 or len(columns[0])>20:raise Invalid('Periksa baris bahan, hasil samping atau biaya (maksimal 20 per bagian).')
        if any(not isinstance(v,str) for column in columns for v in column):raise Invalid('Isian baris tidak valid.')
        values[prefix]=[dict(zip(cols,(v.strip() for v in row),strict=True)) for row in zip(*columns) if any(v.strip() for v in row)]
    return values


def quantity(value,*,positive=False,optional=False):
    if value=='' and optional:return None
    if not isinstance(value,str) or not re.fullmatch(r'[0-9]{1,10}(?:[.,][0-9]{1,6})?',value):raise Invalid('Jumlah menggunakan angka tanpa pemisah ribuan, maksimal enam desimal.')
    q=Decimal(value.replace(',','.'))
    if q>10**9 or (positive and q<=0):raise Invalid('Jumlah hasil utama rencana harus positif dan maksimal satu miliar. Kosongkan jika belum ditetapkan.')
    return format(q.normalize(),'f')


def revision(value):
    if not isinstance(value,str) or not re.fullmatch(r'0|[1-9][0-9]{0,9}',value) or int(value)>=2147483647:raise Invalid('Revisi produk atau formula tidak valid.')
    return int(value)


def parameters(values):
    if values.get('jenis')!='barang':raise Invalid('Produk manufaktur harus berjenis Barang.')
    args=produk.parameters(values,manufacturing=True)
    sku,name,_,category,description,base,sell,buy,price,cost,sales,expense,active,ratios=args
    product=dict(sku=sku,nama=name,kategori=category,deskripsi=description,dasar=base,dijual=sell,dibeli=buy,
        jual=None if price is None else format(price.normalize(),'f'),beli=None if cost is None else format(cost.normalize(),'f'),
        akun_jual=sales,akun_beli=expense,aktif=active,konversi=sorted(ratios,key=lambda r:r['satuan']))
    # Canonical strings agree with PostgreSQL trim_scale; order of formula rows is meaningful.
    for row in product['konversi']:
        for k in ('qty_satuan','qty_dasar'):row[k]=format(Decimal(row[k]).normalize(),'f')
    def material(row,optional=False):
        try:ident=str(UUID(row['produk']))
        except (ValueError,TypeError):raise Invalid('Pilih Barang pada setiap baris formula.') from None
        if not produk.KODE_SATUAN.fullmatch(row['satuan']):raise Invalid('Pilih satuan milik Barang pada setiap baris.')
        return dict(produk=ident,satuan=row['satuan'],jumlah=quantity(row['jumlah'],optional=optional))
    if not 1<=len(values['bahan'])<=20:raise Invalid('Tambahkan paling sedikit satu bahan atau komponen.')
    if not produk.KODE_SATUAN.fullmatch(values['formula_satuan']):raise Invalid('Pilih satuan hasil utama.')
    note=values['formula_catatan']
    if len(note)>500 or any(ord(c)<32 or 127<=ord(c)<=159 for c in note):raise Invalid('Periksa catatan formula (maksimal 500 karakter).')
    costs=[]
    for row in values['biaya']:
        if not produk.KODE_AKUN.fullmatch(row['akun']):raise Invalid('Pilih akun biaya produksi.')
        amount=produk.angka(row['nilai'],uang=True)*100
        if amount>100000000000000:raise Invalid('Biaya produksi rencana melebihi batas.')
        costs.append(dict(akun=row['akun'],nilai=int(amount)))
    if sum(r['nilai'] for r in costs)>100000000000000:raise Invalid('Total biaya produksi rencana melebihi batas.')
    formula=dict(jumlah_hasil=quantity(values['formula_jumlah'],positive=True,optional=True),satuan_hasil=values['formula_satuan'],
        bahan=[material(r,True) for r in values['bahan']],hasil_samping=[material(r,True) for r in values['samping']],biaya=costs,catatan=note)
    try:key=UUID(values['permintaan'])
    except (ValueError,TypeError):raise Invalid('Identitas penyimpanan tidak valid. Buka kembali formulir.') from None
    return key,revision(values['revisi_formula']),product,formula


def formula_values(payload):
    raw=payload['formula']
    return dict(formula_jumlah='' if raw['jumlah_hasil'] is None else raw['jumlah_hasil'],formula_satuan=raw['satuan_hasil'],formula_catatan=raw['catatan'],
        bahan=[dict(r,jumlah='' if r['jumlah'] is None else r['jumlah']) for r in raw['bahan']],samping=[dict(r,jumlah='' if r['jumlah'] is None else r['jumlah']) for r in raw['hasil_samping']],
        biaya=[dict(akun=r['akun'],nilai=format(Decimal(r['nilai'])/100,'f')) for r in raw['biaya']])


def goods(conn,q='',page=1,selected=(),*,bounded=False):
    records=conn.execute("""SELECT p.id,p.sku,p.nama,p.dasar,p.aktif,m.revisi FROM lajur.produk p
        LEFT JOIN lajur.produk_manufaktur m ON(m.perusahaan_id,m.produk_id)=(p.perusahaan_id,p.id)
        WHERE p.jenis='barang' AND p.aktif AND(strpos(lower(p.nama),lower(%s))>0 OR strpos(lower(p.sku),lower(%s))>0)
        ORDER BY lower(p.nama),p.id LIMIT 21 OFFSET %s""",(q,q,(page-1)*CHOICE_SIZE)).fetchall()
    more=len(records)>CHOICE_SIZE;records=records[:CHOICE_SIZE]
    extra=[]
    ids=list(dict.fromkeys(UUID(str(x)) for x in selected if x))[:40]
    if ids:
        extra=conn.execute("""SELECT p.id,p.sku,p.nama,p.dasar,p.aktif,m.revisi FROM lajur.produk p
            LEFT JOIN lajur.produk_manufaktur m ON(m.perusahaan_id,m.produk_id)=(p.perusahaan_id,p.id)
            WHERE p.jenis='barang' AND p.id=ANY(%s::uuid[]) ORDER BY lower(p.nama),p.id""",(ids,)).fetchall()
    units_by_product={}
    if records or extra:
        units=conn.execute('SELECT produk_id,satuan FROM lajur.konversi_satuan WHERE produk_id=ANY(%s::uuid[]) ORDER BY produk_id,satuan',([r[0] for r in [*records,*extra]],)).fetchall()
        for ident,unit in units:units_by_product.setdefault(ident,[]).append(unit)
    def display(record):
        ident,sku,name,base,active,version=record
        return dict(value=str(ident),label=f'{sku} · {name}'+(' · Manufaktur' if version else '')+(' · Arsip' if not active else ''),
            base=base,units=[dict(code=u,label=u) for u in [base,*units_by_product.get(ident,[])]])
    return choice_page([display(r) for r in records],[display(r) for r in extra],
                       page=page,more=more,bounded=bounded,prepend=True)


def accounts(conn,q='',page=1,selected=(),*,bounded=False):
    rows=conn.execute("""SELECT r.kode,r.nama FROM lajur.rekening r WHERE r.kategori='beban' AND r.saldo_normal='debit'
        AND r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(r.perusahaan_id,r.kode) AND c.aktif)
        AND(strpos(lower(r.kode),lower(%s))>0 OR strpos(lower(r.nama),lower(%s))>0) ORDER BY r.kode LIMIT 21 OFFSET %s""",(q,q,(page-1)*CHOICE_SIZE)).fetchall()
    more=len(rows)>CHOICE_SIZE;rows=rows[:CHOICE_SIZE]
    extra=[]
    if selected:
        extra=conn.execute("SELECT kode,nama FROM lajur.rekening WHERE kode=ANY(%s::text[]) AND kategori='beban' AND saldo_normal='debit' ORDER BY kode",(list(selected)[:20],)).fetchall()
    def display(row):
        c,n=row;return dict(value=c,label=c+' · '+n)
    return choice_page([display(r) for r in rows],[display(r) for r in extra],
                       page=page,more=more,bounded=bounded,prepend=True)
