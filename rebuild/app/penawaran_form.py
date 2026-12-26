"""Bounded native-form parsing; omitted paired item columns never shift rows."""
import re
from uuid import uuid4
from . import penawaran as domain
from .tampilan_tanggal import hari_ini
CONTROL={'csrf','company','permintaan','revisi','status','fingerprint','aksi'}
HEADER=domain.HEADER-{'item'}

def initial(active,request,record=None):
    raw=record['snapshot']['isian']if record else dict(pelanggan='',tanggal=hari_ini().isoformat(),jatuh_tempo='',termin='',referensi='',harga_termasuk_pajak=False,pesan='',item=[dict(id=str(uuid4()),produk='',produk_revisi='',deskripsi='',jumlah='1',satuan='',harga='',diskon_jenis='persen',diskon='0',versi_ppn='')])
    return dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),revisi=str(record['revisi']if record else 0),status=record['status']if record else'draf',fingerprint='',aksi='simpan',raw=raw)

def parse(data):
    pairs=list(data.multi_items());names=[key for key,value in pairs]
    if len(pairs)>500 or len(set(names))!=len(names)or any(type(value)is not str for _,value in pairs):
        raise domain.Invalid('dokumen','Kolom formulir berulang atau tidak sah.')
    values=dict(pairs);rows={}
    for key,value in pairs:
        if key in CONTROL|HEADER:continue
        m=re.fullmatch(r'item\.(0|[1-9][0-9]?)\.([a-z_]+)',key)
        if not m or m[2]not in domain.ITEM:raise domain.Invalid('dokumen','Kolom formulir tidak dikenal.')
        index=int(m[1]);rows.setdefault(index,{})[m[2]]=value
    if not rows or sorted(rows)!=list(range(len(rows)))or len(rows)>domain.MAX_ITEMS or any(set(row)!=domain.ITEM for row in rows.values()):
        raise domain.Invalid('item','Baris produk tidak lengkap. Isian tidak boleh bergeser.')
    if not CONTROL<=values.keys()or not(HEADER-{'harga_termasuk_pajak'})<=values.keys()or values.get('harga_termasuk_pajak','0')not in('0','1'):
        raise domain.Invalid('dokumen','Isian Penawaran tidak lengkap.')
    if not re.fullmatch(r'(0|[1-9][0-9]{0,9})',values['revisi'])or int(values['revisi'])>2147483646:
        raise domain.Invalid('revisi','Revisi Penawaran tidak sah.')
    if values['status']not in domain.STATES or values['aksi']not in('simpan','hitung'):
        raise domain.Invalid('status','Status atau tindakan Penawaran tidak sah.')
    for key in('company','permintaan'):domain.ident(values[key],key)
    if values['fingerprint']and not re.fullmatch('[0-9a-f]{64}',values['fingerprint']):raise domain.Invalid('ringkasan','Ringkasan Penawaran tidak sah.')
    raw={key:values.get(key,'')for key in HEADER};raw['harga_termasuk_pajak']=values.get('harga_termasuk_pajak')=='1';raw['item']=[rows[i]for i in range(len(rows))]
    return {**{key:values[key]for key in CONTROL},'raw':raw}
