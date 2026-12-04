"""Manual journal contract; canonical ledger remains the only balance source."""
from datetime import date,datetime
from zoneinfo import ZoneInfo
import re
from uuid import UUID
from psycopg.types.json import Jsonb
from .jurnal import JurnalTidakValid,validasi_baris
from .isian_tanggal import parse
BASE='/jurnal-umum'
Invalid=JurnalTidakValid
FIELDS=('tanggal','nomor','referensi','baris')
def today():return datetime.now(ZoneInfo('Asia/Jakarta')).date()
def clean(value,label,limit):
    if not isinstance(value,str) or len(value)>limit or re.search(r'[\x00-\x1f\x7f-\x9f]',value):
        raise Invalid(label+' tidak valid.')
    return value.strip()
def payload(values):
    try:day=parse(values['tanggal'])
    except (ValueError,TypeError):raise Invalid('Isi Tanggal Transaksi dengan format tanggal-bulan-tahun.') from None
    if not date(1900,1,1)<=day<=date(9999,12,31):raise Invalid('Tanggal transaksi di luar batas.')
    rows=values['baris']
    if not isinstance(rows,list) or not 2<=len(rows)<=50 or any(not isinstance(r,dict) for r in rows):raise Invalid('Isi2 sampai50 baris jurnal.')
    descriptions=[clean(r.get('deskripsi'),'Deskripsi baris '+str(i+1),500) for i,r in enumerate(rows)]
    lines=validasi_baris([dict(akun=clean(r.get('akun'),'Akun',200),debit=r.get('debit') or '0',kredit=r.get('kredit') or '0') for r in rows])
    return dict(tanggal=day.isoformat(),nomor=clean(values['nomor'],'Nomor',80),referensi=clean(values['referensi'],'Referensi',500),
        baris=[dict(akun=r.akun,deskripsi=d,debit=r.debit,kredit=r.kredit) for r,d in zip(lines,descriptions,strict=True)])
def amount(value):return f'{value//100}.{value%100:02d}'
def values_from(row):
    return dict(tanggal=row['tanggal'].isoformat(),nomor=row['nomor'],referensi=row['referensi'],
        baris=[dict(r,debit=amount(r['debit']),kredit=amount(r['kredit'])) for r in row['baris']])
def form_values(data):
    allowed={'csrf','company','permintaan','revisi','tanggal','nomor','referensi','akun','deskripsi','debit','kredit','aksi'}
    if set(data)-allowed:raise Invalid('Isian jurnal tidak dikenal.')
    for key in allowed-{'akun','deskripsi','debit','kredit'}:
        if len(data.getlist(key))>1:raise Invalid('Isian jurnal berulang tidak valid.')
    cols=[data.getlist(k) for k in ('akun','deskripsi','debit','kredit')]
    if len({len(c) for c in cols})!=1 or not 2<=len(cols[0])<=50:raise Invalid('Isi2 sampai50 baris jurnal.')
    return dict(tanggal=data.get('tanggal',''),nomor=data.get('nomor',''),referensi=data.get('referensi',''),
        baris=[dict(zip(('akun','deskripsi','debit','kredit'),r,strict=True)) for r in zip(*cols,strict=True)],
        csrf=data.get('csrf',''),company=data.get('company',''),permintaan=data.get('permintaan',''),revisi=data.get('revisi','0'),aksi=data.get('aksi','simpan'))
COLUMNS='id,akar_id,versi,aksi,tanggal,nomor,referensi,baris,jurnal_id,pembalik_id,asal_id,waktu,permintaan_id,payload'
def rows(cursor):return [dict(zip(COLUMNS.split(','),r,strict=True)) for r in cursor.fetchall()]
def source(conn,root):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_manual WHERE akar_id=%s ORDER BY versi DESC LIMIT 1',(root,)))
    return found[0] if found else None
def history(conn,root):return rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_manual WHERE akar_id=%s ORDER BY versi DESC LIMIT 100',(root,)))
def receipt(conn,key,actor):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_manual WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)))
    return found[0] if found else None
def listing(conn,page=1):
    if not 1<=page<=10000:raise Invalid('Halaman tidak valid.')
    return rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_manual j WHERE NOT EXISTS(SELECT FROM lajur.jurnal_manual n WHERE n.akar_id=j.akar_id AND n.versi>j.versi) ORDER BY waktu DESC,id DESC LIMIT 51 OFFSET %s',((page-1)*50,)))
def accounts(conn,selected=()):
    return conn.execute('SELECT kode,nama,aktif AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.induk_kode=r.kode AND c.aktif) FROM lajur.rekening r WHERE aktif OR kode=ANY(%s) ORDER BY kode LIMIT 2001',(list(selected),)).fetchall()
def period_reason(conn,row):
    found=conn.execute('SELECT lajur.periode_jurnal_manual35(%s)',(row['tanggal'],)).fetchone()
    return '' if found==(True,) else 'Periode tanggal jurnal terkunci atau tidak tersedia.'
def store(conn,root,values,kind):
    try:key=UUID(values['permintaan']);revision=int(values['revisi'])
    except (ValueError,TypeError):raise Invalid('Identitas atau revisi permintaan tidak valid.') from None
    if str(revision)!=values['revisi'] or revision<0:raise Invalid('Revisi tidak valid.')
    return conn.execute('SELECT lajur.simpan_jurnal_manual35(%s,%s,%s,%s,%s)',(root,revision,key,kind,Jsonb(payload(values)))).fetchone()[0]
