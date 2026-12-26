"""Strict native form transport for one company's customer advance."""
from copy import deepcopy
import re
from uuid import uuid4
from . import dp_pemesanan as domain
from .tampilan_tanggal import hari_ini
CONTROL={'csrf','company','permintaan','revisi','order_revisi','fingerprint','aksi'}
HEADER=domain.FIELDS

def initial(active,request,order,record=None):
    raw=deepcopy(record.get('snapshot',{}).get('isian',{})) if record else {}
    if not raw:
        raw=dict(tanggal=hari_ini().isoformat(),rekening='',akun_uang_muka='',jumlah='',referensi='')
        if record:
            raw.update(tanggal=str(record.get('tanggal','')),jumlah=domain.amount_input(record['jumlah_minor']),referensi=record.get('referensi',''))
    return dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),
        revisi=str(record['revisi']if record else 0),order_revisi=str(order['revisi']),
        fingerprint='',aksi='simpan',raw=raw)

def parse(data):
    pairs=list(data.multi_items());names=[key for key,value in pairs]
    if len(pairs)!=len(CONTROL|HEADER)or len(set(names))!=len(names)or set(names)!=CONTROL|HEADER or any(type(value)is not str for _,value in pairs):
        raise domain.Invalid('dokumen','Isian DP tidak lengkap, berulang, atau mempunyai kolom yang tidak dikenal.')
    values=dict(pairs)
    for key in('company','permintaan'):domain.ident(values[key],key)
    for key in('revisi','order_revisi'):
        if not re.fullmatch(r'(0|[1-9][0-9]{0,9})',values[key])or int(values[key])>2147483646 or(key=='order_revisi'and values[key]=='0'):
            raise domain.Invalid(key,'Versi DP atau Pemesanan tidak sah.')
    if values['aksi']not in('simpan','hitung'):
        raise domain.Invalid('aksi','Tindakan DP tidak sah.')
    if values['fingerprint']and not re.fullmatch('[0-9a-f]{64}',values['fingerprint']):
        raise domain.Invalid('fingerprint','Pratinjau DP tidak sah.')
    if not values['csrf']or len(values['csrf'])>512:
        raise domain.Invalid('csrf','Identitas formulir tidak sah.')
    return {**{key:values[key]for key in CONTROL},'raw':{key:values[key]for key in HEADER}}
