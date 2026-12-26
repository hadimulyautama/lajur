"""Strict shipment transport: immutable order source and explicit handover."""
from copy import deepcopy
import re
from uuid import uuid4
from . import pengiriman as domain
from .tampilan_tanggal import hari_ini
CONTROL={'csrf','company','permintaan','revisi','order_revisi','pesanan','fingerprint','aksi'}
HEADER=domain.FIELDS

def initial(active,request,order,record=None,*,item=''):
    raw=deepcopy(record.get('snapshot',{}).get('isian',{}))if record else{}
    if not raw:
        raw=dict(tanggal=hari_ini().isoformat(),jatuh_tempo='',gudang='',item=str(item or''),jumlah='',akun_belum_tagih='',akun_pendapatan='',referensi='',serah_terima='')
    return dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),
        revisi=str(record['revisi']if record else 0),order_revisi=str(order['revisi']),pesanan=str(order['id']),
        fingerprint='',aksi='simpan',raw=raw)

def parse(data):
    pairs=list(data.multi_items());names=[key for key,value in pairs];required=CONTROL|HEADER-{'serah_terima'}
    if len(pairs)>len(CONTROL|HEADER)or len(set(names))!=len(names)or not required<=set(names)or set(names)-(CONTROL|HEADER)or any(type(value)is not str for _,value in pairs):
        raise domain.Invalid('dokumen','Isian Pengiriman tidak lengkap, berulang, atau mempunyai kolom yang tidak dikenal.')
    values=dict(pairs)
    for key in('company','permintaan','pesanan'):domain.ident(values[key],key)
    for key in('revisi','order_revisi'):
        if not re.fullmatch(r'(0|[1-9][0-9]{0,9})',values[key])or int(values[key])>2147483646 or(key=='order_revisi'and values[key]=='0'):
            raise domain.Invalid(key,'Versi Pengiriman atau Pemesanan tidak sah.')
    if values['aksi']not in('simpan','hitung'):raise domain.Invalid('aksi','Tindakan Pengiriman tidak sah.')
    if values['fingerprint']and not re.fullmatch('[0-9a-f]{64}',values['fingerprint']):
        raise domain.Invalid('fingerprint','Pratinjau Pengiriman tidak sah.')
    if not values['csrf']or len(values['csrf'])>512:raise domain.Invalid('csrf','Identitas formulir tidak sah.')
    if values.get('serah_terima','')not in('','ya'):
        raise domain.Invalid('serah_terima','Konfirmasi serah terima tidak sah.')
    return {**{key:values[key]for key in CONTROL},'raw':{key:values.get(key,'')for key in HEADER}}
