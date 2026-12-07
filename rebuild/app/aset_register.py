"""Operational asset register candidate. Never posts money, stock or depreciation.

Unwired until owner acceptance. SQL candidate is outside production migrations.
Only human register metadata and actual arrival/readiness facts are writable.
"""
from datetime import date
from uuid import UUID
import re
from psycopg.types.json import Jsonb
from .isian_tanggal import parse as parse_date

BASE='/aset-tetap'
FIELDS=('nomor','nama','kategori','catatan','mode')
COMMON=('csrf','company','permintaan','revisi')
ACTIONS=('tambah','ubah_info','catat_tiba','catat_siap')
FUNCTION='lajur.simpan_aset_register(uuid,integer,uuid,text,jsonb)'

class Invalid(ValueError):
    pass


def parse(form,action):
    if action not in ACTIONS:raise Invalid('Tindakan register tidak tersedia.')
    expected=COMMON+(FIELDS if action in ('tambah','ubah_info') else ('tanggal',))
    pairs=list(form.multi_items())
    if len(pairs)!=len(expected) or {k for k,v in pairs}!=set(expected) or any(type(v)is not str for k,v in pairs):
        raise Invalid('Isian tidak sesuai atau berulang. Tanggal penyusutan tidak diterima.')
    values=dict(pairs)
    try:
        for k in ('company','permintaan'):UUID(values[k])
        if not re.fullmatch(r'0|[1-9][0-9]{0,8}',values['revisi']):raise ValueError
    except (ValueError,TypeError):raise Invalid('Identitas register tidak sah.') from None
    data={k:values[k] for k in expected if k not in COMMON}
    if action in ('tambah','ubah_info'):
        for key,limit,minimum in (('nomor',80,1),('nama',160,1),('kategori',80,0),('catatan',1000,0)):
            data[key]=data[key].strip()
            if not minimum<=len(data[key])<=limit or any(ord(c)<32 or 127<=ord(c)<=159 for c in data[key]):
                raise Invalid('Periksa '+key+' aset.')
        if data['mode'] not in ('dengan','tanpa'):raise Invalid('Pilih Dengan atau Tanpa Penyusutan.')
    else:
        try:data['tanggal']=parse_date(data['tanggal']).isoformat()
        except ValueError:raise Invalid('Isi tanggal nyata secara eksplisit.') from None
    return values,data


def store(conn,ident,values,data,action):
    return conn.execute('SELECT lajur.simpan_aset_register(%s,%s,%s,%s,%s)',
        (ident,int(values['revisi']),UUID(values['permintaan']),action,Jsonb(data))).fetchone()[0]


def known(conn,ident,actor,values,data,action):
    payload=dict(aset=str(ident),revisi=int(values['revisi']),aksi=action,data=data)
    row=conn.execute('SELECT aset_id,pengguna_id,payload FROM lajur.audit_aset_register WHERE permintaan_id=%s',
                     (UUID(values['permintaan']),)).fetchone()
    if row and (str(row[0]),str(row[1]),row[2])!=(str(ident),str(actor),payload):
        raise Invalid('Request telah dipakai untuk isian lain. Jangan buat request baru.')
    return row[0] if row else None


SELECT='SELECT id,revisi,nomor,nama,kategori,catatan,mode,tanggal_tiba,tanggal_siap,tanggal_mulai FROM lajur.aset_register'
NAMES=('id','revisi','nomor','nama','kategori','catatan','mode','tanggal_tiba','tanggal_siap','tanggal_mulai')


def get(conn,ident):
    row=conn.execute(SELECT+' WHERE id=%s',(ident,)).fetchone()
    return dict(zip(NAMES,row)) if row else None


def listing(conn,*,q='',status='semua',page=1,size=20):
    if type(page)is not int or not 1<=page<=100000 or size not in (10,20,50,100) or len(q)>160 or status not in ('semua','belum_tiba','belum_siap','siap'):
        raise Invalid('Filter register tidak sah.')
    where=" WHERE strpos(lower(nomor||' '||nama||' '||kategori),lower(%s))>0 AND(%s='semua' OR(%s='belum_tiba' AND tanggal_tiba IS NULL) OR(%s='belum_siap' AND tanggal_tiba IS NOT NULL AND tanggal_siap IS NULL) OR(%s='siap' AND tanggal_siap IS NOT NULL))"
    args=(q,status,status,status,status)
    total=conn.execute('SELECT count(*) FROM lajur.aset_register'+where,args).fetchone()[0]
    rows=conn.execute(SELECT+where+' ORDER BY lower(nama),id LIMIT %s OFFSET %s',(*args,size+1,(page-1)*size)).fetchall()
    return dict(items=[dict(zip(NAMES,r)) for r in rows[:size]],more=len(rows)>size,total=total)


def history(conn,ident):
    return conn.execute('SELECT revisi,aksi,waktu,pengguna_id,sebelum,sesudah FROM lajur.audit_aset_register WHERE aset_id=%s ORDER BY revisi',(ident,)).fetchall()


def status(item):
    return ('Belum tiba' if not item['tanggal_tiba'] else 'Belum siap digunakan' if not item['tanggal_siap'] else 'Siap digunakan',
            'Tanpa Penyusutan' if item['mode']=='tanpa' else 'Belum Dimulai')
