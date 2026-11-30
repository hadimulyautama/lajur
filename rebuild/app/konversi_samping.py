"""Multi-output adapter. Actual source costs and allocation proof are authoritative in PostgreSQL."""
from decimal import Decimal
import psycopg
from psycopg.types.json import Jsonb
from . import konversi_produk as legacy,produk
CONTRACT='konversi-multioutput30-v1'
class AllocationInvalid(legacy.Invalid):pass

def output_parameters(values):
    rows=values.get('samping',[]);basis=values.get('dasar_alokasi','')
    if len(rows)>20:raise AllocationInvalid('Maksimal 20 baris hasil samping.')
    if len(basis)>480 or any(ord(c)<32 or 127<=ord(c)<=159 for c in basis):raise AllocationInvalid('Dasar alokasi maksimal 480 karakter tanpa karakter kontrol.')
    if rows and not basis:raise AllocationInvalid('Isi dasar alokasi biaya hasil samping.')
    result=[];seen={str(legacy.stock.uuid(values['produk'],'produk manufaktur'))}
    for n,row in enumerate(rows,1):
        try:
            ident=str(legacy.stock.uuid(row['produk'],'barang hasil samping'))
            if ident in seen:raise legacy.Invalid('SKU hasil harus berbeda; gabungkan jumlah dan nilai untuk SKU yang sama.')
            seen.add(ident);unit=row['satuan']
            if not produk.KODE_SATUAN.fullmatch(unit):raise legacy.Invalid('Pilih satuan hasil samping.')
            qty=legacy.quantity(row['jumlah'],zero=True)
            if row['nilai']=='':raise legacy.Invalid('Nilai biaya belum ditetapkan; tulis nol secara eksplisit bila nilainya nol.')
            minor=produk.angka(row['nilai'],uang=True)*100
            if minor>legacy.stock.MAX_MINOR:raise legacy.Invalid('Nilai biaya melebihi batas jurnal.')
            if Decimal(qty)==0 and minor!=0:raise legacy.Invalid('Hasil yang tidak dihasilkan harus berbiaya nol.')
            result.append(dict(produk=ident,satuan=unit,jumlah=qty,nilai=int(minor)))
        except (legacy.Invalid,produk.IsianTidakValid) as exc:raise AllocationInvalid('Hasil samping '+str(n)+': '+str(exc)) from None
    return result,basis

def arguments(ident,values):
    wh,when,product,revision,reference,qty,unit,ingredients,costs=legacy.parameters(values)
    return (ident,wh,when,product,revision,reference,Decimal(qty),unit,Jsonb(ingredients),Jsonb(costs))

def preview(conn,ident,values):
    args=arguments(ident,values)
    try:
        sides,basis=output_parameters(values)
        # A failed full preview must roll back its savepoint before the read-only cost quote.
        with conn.transaction():
            # The snapshot and its fingerprint share one read-only evaluation.
            row=conn.execute("WITH x AS MATERIALIZED (SELECT lajur.snapshot_konversi30(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) s) SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM x",args+(Jsonb(sides),basis)).fetchone()
        return row
    except (AllocationInvalid,psycopg.errors.InvalidParameterValue) as exc:
        message=str(exc) if isinstance(exc,AllocationInvalid) else exc.diag.message_primary or 'Periksa alokasi hasil.'
        snap=conn.execute('SELECT lajur.kutip_biaya_konversi30(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',args).fetchone()[0]
        snap['allocation_error']=message
        return snap,''

def store(conn,ident,values):
    sides,basis=output_parameters(values);args=arguments(ident,values)
    key=legacy.stock.uuid(values['permintaan'],'identitas permintaan');fp=values['fingerprint']
    if not legacy.re.fullmatch(r'[0-9a-f]{64}',fp):raise legacy.Invalid('Hitung dampak lengkap sebelum menyimpan.')
    return conn.execute('SELECT lajur.simpan_konversi30(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(ident,key,fp)+args[1:]+(Jsonb(sides),basis)).fetchone()[0]
