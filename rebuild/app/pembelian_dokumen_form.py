"""Bounded form envelope for new supplier goods; no persistence side effects."""
import re,json
from uuid import uuid4
from . import pembelian_dokumen as domain
from .tampilan_tanggal import hari_ini
CONTROL=frozenset(('csrf','company','permintaan','event','revisi','jenis','aksi','alasan'))
HEADER=domain.HEADER-{'item'}


def blank_item():
    return dict(id=str(uuid4()),produk='',nama='',jenis='',merek='',model='',
                spesifikasi='',deskripsi='',jumlah='1',satuan='unit',harga='')


def initial(company,csrf,kind='penawaran',record=None):
    if kind not in tuple(domain.BASES):raise domain.Invalid('jenis','Jenis dokumen tidak tersedia.')
    raw=record['snapshot']['isian']if record else dict(pemasok='',tanggal=hari_ini().isoformat(),berlaku_sampai='',nomor_pemasok='',termin='',referensi='',pesan='',item=[blank_item()])
    return dict(csrf=csrf,company=str(company),permintaan=str(uuid4()),event=str(uuid4()),
                revisi=str(record['revisi']if record else 0),jenis=kind,aksi='simpan',alasan='',raw=raw)


def parse(data):
    pairs=list(data.multi_items());names=[key for key,value in pairs]
    if len(pairs)>500 or len(set(names))!=len(names)or any(type(value)is not str or len(value)>2000 for _,value in pairs):
        raise domain.Invalid('dokumen','Kolom berulang, terlalu panjang atau tidak sesuai.')
    values=dict(pairs);rows={}
    for key,value in pairs:
        if key in CONTROL|HEADER:continue
        match=re.fullmatch(r'item\.(0|[1-9][0-9]?)\.([a-z_]+)',key)
        if not match or match[2]not in domain.ITEM:raise domain.Invalid('dokumen','Kolom formulir tidak dikenal.')
        rows.setdefault(int(match[1]),{})[match[2]]=value
    if not CONTROL<=values.keys()or not HEADER<=values.keys()or not rows or sorted(rows)!=list(range(len(rows)))or len(rows)>domain.MAX_ITEMS or any(set(row)!=domain.ITEM for row in rows.values()):
        raise domain.Invalid('item','Isian atau baris barang tidak lengkap; tidak ada perubahan disimpan.')
    for name in ('company','permintaan','event'):domain.ident(values[name],name)
    if not re.fullmatch(r'0|[1-9][0-9]{0,9}',values['revisi'])or int(values['revisi'])>2147483646:
        raise domain.Invalid('revisi','Revisi dokumen tidak sah.')
    if values['jenis']not in tuple(domain.BASES)or values['aksi']not in('simpan','tambah_baris')and not re.fullmatch(r'hapus_baris\.(0|[1-9][0-9]?)',values['aksi']):
        raise domain.Invalid('aksi','Tindakan formulir tidak tersedia.')
    raw={key:values[key]for key in HEADER};raw['item']=[rows[i]for i in range(len(rows))]
    return {**{key:values[key]for key in CONTROL},'raw':raw}


def edit_rows(values,*,record):
    """Only mutate this submitted form copy. Never call a writer or allocate numbers."""
    import copy
    result=copy.deepcopy(values);rows=result['raw']['item'];action=result['aksi']
    if record and record['snapshot'].get('asal_penawaran'):
        raise domain.Invalid('item', 'Pesanan bersumber saat ini mempertahankan seluruh baris; pemesanan sebagian belum tersedia.')
    if action=='tambah_baris':
        if len(rows)>=domain.MAX_ITEMS:raise domain.Invalid('item','Maksimal40baris barang.')
        rows.append(blank_item())
    elif action.startswith('hapus_baris.'):
        index=int(action.split('.')[1])
        if index>=len(rows)or len(rows)==1:raise domain.Invalid('item','Sisakan minimal satu baris barang.')
        del rows[index]
    else:raise domain.Invalid('aksi','Tidak ada perubahan baris.')
    result['aksi']='simpan'
    return result


def check_storage_size(raw):
    """Mirror the existing SQL JSONB text bound before calling its writer.

    Whitespace matches JSONB text output; key order cannot change byte length.
    This is separate from the percent-encoded HTTP body limit.
    """
    if len(json.dumps(raw,ensure_ascii=False,separators=(', ',': ')).encode('utf-8'))>262144:
        raise domain.Invalid('dokumen','Rincian dokumen terlalu panjang. Ringkas spesifikasi atau deskripsi; seluruh isian tetap tersedia.')
