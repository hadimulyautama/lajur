"""Private sales entry contract; deliberately not wired into HTTP.

Caller owns the fresh transaction and COMMIT. No privilege changes, role switch,
new connection, retries, caller SQL, commits or fallback to internal APIs here.
"""
from datetime import date
from types import MappingProxyType
from uuid import UUID
import json,math,re
from psycopg.types.json import Jsonb
from .penjualan_kontrak47 import Invalid

OPERATIONS=MappingProxyType({
    'pratinjau_tagihan47': ('preview', (('akar', 'uuid'), ('revisi', 'int'), ('raw', 'raw')), MappingProxyType({})),
    'simpan_tagihan47': ('event', (('akar', 'uuid'), ('revisi', 'int'), ('key', 'uuid'), ('raw', 'raw'), ('fp', 'fp')), MappingProxyType({})),
    'pratinjau_koreksi_tagihan47': ('preview', (('akar', 'uuid'), ('revisi', 'int'), ('raw', 'raw'), ('alasan', 'reason')), MappingProxyType({})),
    'simpan_koreksi_tagihan47': ('event', (('akar', 'uuid'), ('revisi', 'int'), ('key', 'uuid'), ('raw', 'raw'), ('alasan', 'reason'), ('fp', 'fp')), MappingProxyType({})),
    'pratinjau_hapus_tagihan47': ('preview', (('akar', 'uuid'), ('revisi', 'int'), ('alasan', 'reason')), MappingProxyType({})),
    'hapus_tagihan47': ('event', (('akar', 'uuid'), ('revisi', 'int'), ('key', 'uuid'), ('alasan', 'reason'), ('fp', 'fp')), MappingProxyType({})),
    'pratinjau_penerimaan47': ('preview', (('tagihan', 'uuid'), ('akar', 'uuid'), ('revisi', 'int'), ('aksi', 'action'), ('raw', 'raw')), MappingProxyType({})),
    'simpan_penerimaan47': ('event', (('tagihan', 'uuid'), ('akar', 'uuid'), ('revisi', 'int'), ('key', 'uuid'), ('aksi', 'action'), ('raw', 'raw'), ('fp', 'fp')), MappingProxyType({})),
    'pratinjau_dp_penjualan47': ('preview', (('order', 'uuid'), ('order_revisi', 'positive_int'), ('akar', 'uuid'), ('revisi', 'int'), ('aksi', 'action'), ('raw', 'raw')), MappingProxyType({})),
    'simpan_dp_penjualan47': ('event', (('order', 'uuid'), ('order_revisi', 'positive_int'), ('akar', 'uuid'), ('revisi', 'int'), ('key', 'uuid'), ('aksi', 'action'), ('raw', 'raw'), ('fp', 'fp')), MappingProxyType({})),
    'pratinjau_alokasi_dp47': ('preview', (('sumber', 'uuid'), ('versi', 'uuid'), ('tagihan', 'uuid'), ('akar', 'uuid'), ('revisi', 'int'), ('aksi', 'action'), ('raw', 'raw')), MappingProxyType({})),
    'simpan_alokasi_dp47': ('event', (('sumber', 'uuid'), ('versi', 'uuid'), ('tagihan', 'uuid'), ('akar', 'uuid'), ('revisi', 'int'), ('key', 'uuid'), ('aksi', 'action'), ('raw', 'raw'), ('fp', 'fp')), MappingProxyType({})),
    'pratinjau_retur47': ('preview', (('tagihan', 'uuid'), ('akar', 'uuid'), ('raw', 'raw')), MappingProxyType({})),
    'simpan_retur47': ('event', (('tagihan', 'uuid'), ('akar', 'uuid'), ('key', 'uuid'), ('raw', 'raw'), ('fp', 'fp')), MappingProxyType({})),
    'pratinjau_koreksi_retur47': ('preview', (('tagihan', 'uuid'), ('akar', 'uuid'), ('revisi', 'int'), ('aksi', 'action'), ('raw', 'raw')), MappingProxyType({})),
    'simpan_koreksi_retur47': ('event', (('tagihan', 'uuid'), ('akar', 'uuid'), ('revisi', 'int'), ('key', 'uuid'), ('aksi', 'action'), ('raw', 'raw'), ('fp', 'fp')), MappingProxyType({})),
    'pratinjau_refund47': ('preview', (('akar', 'uuid'), ('revisi', 'int'), ('aksi', 'action'), ('jenis', 'refund_kind'), ('raw', 'raw')), MappingProxyType({})),
    'simpan_refund47': ('event', (('akar', 'uuid'), ('revisi', 'int'), ('key', 'uuid'), ('aksi', 'action'), ('jenis', 'refund_kind'), ('raw', 'raw'), ('fp', 'fp')), MappingProxyType({})),
    'posisi_tagihan47': ('object', (('akar', 'uuid'), ('versi', 'int'), ('cutoff', 'date')), MappingProxyType({'versi': None, 'cutoff': None})),
    'daftar_tagihan47': ('rows', (('page', 'page'), ('size', 'size'), ('query', 'query'), ('status', 'status')), MappingProxyType({'query': '', 'status': ''})),
    'rincian_sumber_tagihan53': ('object', (('ids', 'uuids'), ('tagihan', 'uuid')), MappingProxyType({'tagihan': None})),
    'posisi_aksi_penjualan53': ('object', (('jenis', 'kind'), ('akar', 'uuid'), ('versi', 'positive_int')), MappingProxyType({'versi': None})),
    'posisi_dana_penjualan53': ('object', (('sumber', 'uuid'), ('versi', 'uuid')), MappingProxyType({'versi': None})),
    'daftar_dana_pesanan53': ('rows', (('order', 'uuid'), ('page', 'page'), ('limit', 'limit')), MappingProxyType({'page': 1, 'limit': 40})),
    'daftar_dana_tagihan53': ('rows', (('tagihan', 'uuid'), ('page', 'page'), ('limit', 'limit')), MappingProxyType({'page': 1, 'limit': 40})),
    'sumber_retur_tagihan53': ('rows', (('tagihan', 'uuid'),), MappingProxyType({})),
})
MODULES=frozenset(('0047_penjualan_fondasi','0048_tagihan_barang','0049_penyelesaian_penjualan','0050_koreksi_retur_penjualan',
 '0051_penjualan_kontrak','0052_penjualan_proof','0053_penjualan_baca','0054_pengiriman_pajak','0055_penjualan_keuangan_proof','0056_penjualan_entrypoint'))
HASH=re.compile(r'^[0-9a-f]{64}$');MAX_PAYLOAD=262144


def _uuid(value,field):
    if not isinstance(value,(str,UUID)):raise Invalid(field,'Identitas tidak sah.')
    try:return str(UUID(str(value)))
    except(ValueError,TypeError,AttributeError):raise Invalid(field,'Identitas tidak sah.')from None


def _raw_json(value):
    # No default=str: arbitrary objects, money and dates never silently change type.
    if value is None or type(value)in(str,bool,int):return value
    if type(value)is list:return[_raw_json(item)for item in value]
    if type(value)is dict and all(type(key)is str for key in value):return{key:_raw_json(item)for key,item in value.items()}
    raise Invalid('raw','Jenis data JSON tidak didukung.')


def _value(tag,value,field):
    if tag=='uuid':return _uuid(value,field)
    if tag=='uuids':
        if type(value)not in(list,tuple)or not 1<=len(value)<=40:raise Invalid(field,'Pilih satu sampai40 sumber berbeda.')
        result=[_uuid(item,field)for item in value]
        if len(set(result))!=len(result):raise Invalid(field,'Sumber tidak boleh berulang.')
        return result
    if tag=='raw':
        if type(value)is not dict:raise Invalid(field,'Isian transaksi harus berupa objek.')
        return _raw_json(value)
    if tag in('int','positive_int','page','size','limit'):
        if type(value)is not int or not 0<=value<=2147483646:raise Invalid(field,'Nomor versi atau halaman tidak sah.')
        if tag in('positive_int','page')and value<1 or tag=='page'and value>100000 or tag=='size'and value not in(10,20,50,100)or tag=='limit'and value not in(10,20,40,50,100):raise Invalid(field,'Batas atau halaman di luar pilihan yang sah.')
        return value
    if tag=='date':
        if type(value)is date:return value.isoformat()
        if type(value)is not str or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',value):raise Invalid(field,'Tanggal ISO tidak sah.')
        try:return date.fromisoformat(value).isoformat()
        except ValueError:raise Invalid(field,'Tanggal ISO tidak sah.')from None
    if type(value)is not str:raise Invalid(field,'Kolom operasi harus berupa teks.')
    choices={'action':{'buat','ubah','hapus'},'kind':{'penerimaan','uang_muka','alokasi','retur','refund'},'refund_kind':{'dp','retur'},'status':{'','belum_dibayar','sebagian','lunas','kredit_pelanggan','dihapus'}}
    if tag in choices and value not in choices[tag]or tag=='fp'and not HASH.fullmatch(value)or tag=='query'and len(value)>160 or tag=='reason'and not 1<=len(value.strip())<=1000:raise Invalid(field,'Periksa tindakan, identitas dan ringkasan operasi.')
    return value


def payload(operation,values):
    if type(operation)is not str or operation not in OPERATIONS:raise Invalid('operasi','Operasi Penjualan tidak tersedia.')
    if type(values)is not dict:raise Invalid('payload','Isian operasi harus berupa objek.')
    _,args,defaults=OPERATIONS[operation];fields=dict(args)
    if set(values)-set(fields)or set(fields)-set(defaults)-set(values):raise Invalid('payload','Kolom operasi tidak lengkap atau tidak dikenal.')
    result={}
    for field,tag in args:
        value=values.get(field,defaults.get(field))
        result[field]=None if value is None and field in defaults and defaults[field]is None else _value(tag,value,field)
    if len(json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8'))>MAX_PAYLOAD:raise Invalid('payload','Isian operasi terlalu besar.')
    return result


def _json_result(value):
    if value is None or type(value)in(str,bool,int):return
    if type(value)is float and math.isfinite(value):return
    if type(value)is list:
        for item in value:_json_result(item)
        return
    if type(value)is dict and all(type(key)is str for key in value):
        for item in value.values():_json_result(item)
        return
    raise ValueError('Hasil kontrak Penjualan tidak sah.')


def _data(operation,normal,envelope):
    kind=OPERATIONS[operation][0]
    if type(envelope)is not dict or set(envelope)!={'kind','data'}or envelope['kind']!=kind:raise ValueError('Envelope Penjualan tidak sesuai.')
    value=envelope['data'];_json_result(value)
    if kind=='event':
        if type(value)is not str:raise ValueError('Identitas hasil tidak sah.')
        try:result=UUID(value)
        except ValueError:raise ValueError('Identitas hasil tidak sah.')from None
        if str(result)!=value:raise ValueError('Identitas hasil tidak kanonis.')
        return result
    if kind in('object','preview')and type(value)is not dict:raise ValueError('Hasil objek Penjualan tidak sah.')
    if kind=='preview'and(set(value)!={'snapshot','fingerprint'}or type(value['snapshot'])is not dict or type(value['fingerprint'])is not str or not HASH.fullmatch(value['fingerprint'])):raise ValueError('Pratinjau Penjualan tidak sah.')
    if kind=='rows':
        limit=normal['size']+1 if operation=='daftar_tagihan47'else normal['limit']+1 if operation.startswith('daftar_dana_')else 40
        if type(value)is not list or len(value)>limit or any(type(row)is not dict for row in value):raise ValueError('Daftar Penjualan melebihi kontrak halaman.')
    return value


def request(conn,operation,values):
    """One parameterized call; caller owns fresh write boundary and COMMIT."""
    normal=payload(operation,values)
    if OPERATIONS[operation][0]=='event'and getattr(conn,'penjualan_preview',False):
        raise Invalid('operasi','Posting tidak tersedia dari konteks pratinjau.')
    row=conn.execute('SELECT lajur.permintaan_penjualan56(%s,%s)',(operation,Jsonb(normal))).fetchone()
    if not row or len(row)!=1:raise ValueError('Hasil operasi Penjualan belum tersedia.')
    return _data(operation,normal,row[0])


def metadata(conn):
    """Hash-only zero-argument path; never invokes the business entry."""
    row=conn.execute('SELECT lajur.kontrak_penjualan56()').fetchone();envelope=row[0]if row and len(row)==1 else None
    if type(envelope)is not dict or set(envelope)!={'kind','data'}or envelope['kind']!='metadata':raise ValueError('Kontrak Penjualan belum siap.')
    value=envelope['data']
    if type(value)is not dict or set(value)!=MODULES or any(type(v)is not str or not HASH.fullmatch(v)or v=='0'*64 for v in value.values()):raise ValueError('Metadata Penjualan belum lengkap.')
    return value
