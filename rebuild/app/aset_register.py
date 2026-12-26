"""Operational asset register candidate. Never posts money, stock or depreciation.

Unwired until owner acceptance. SQL candidate is outside production migrations.
Only human register metadata and actual arrival/readiness facts are writable.
"""
from . import aset_adapter62 as release62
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
        for key,limit,minimum in (('nomor',80,0 if action=='tambah' else 1),('nama',160,1),('kategori',80,0),('catatan',1000,0)):
            data[key]=data[key].strip()
            if not minimum<=len(data[key])<=limit or any(ord(c)<32 or 127<=ord(c)<=159 for c in data[key]):
                raise Invalid('Periksa '+key+' aset.')
        if data['mode'] not in ('dengan','tanpa','belum_ditentukan'):raise Invalid('Pilih status penyusutan yang sah.')
    else:
        try:data['tanggal']=parse_date(data['tanggal']).isoformat()
        except ValueError:raise Invalid('Isi tanggal nyata secara eksplisit.') from None
    return values,data


def store(conn,ident,values,data,action):
    return conn.execute(release62.sql(conn,'SELECT lajur.simpan_aset_register(%s,%s,%s,%s,%s)'),
        (ident,int(values['revisi']),UUID(values['permintaan']),action,Jsonb(data))).fetchone()[0]


def known(conn,ident,actor,values,data,action):
    payload=dict(aset=str(ident),revisi=int(values['revisi']),aksi=action,data=data)
    row=conn.execute('SELECT aset_id,pengguna_id,payload FROM lajur.audit_aset_register WHERE permintaan_id=%s',
                     (UUID(values['permintaan']),)).fetchone()
    if row and action=='tambah'and data.get('nomor')==''and release62.formal(conn):
        stored=row[2].get('data')if type(row[2])is dict else None
        number=stored.get('nomor')if type(stored)is dict else None
        if type(number)is str and re.fullmatch(r'AST-[0-9]{4}-[0-9]{6,19}',number):payload['data']=data|{'nomor':number}
    if row and (str(row[0]),str(row[1]),row[2])!=(str(ident),str(actor),payload):
        raise Invalid('Request telah dipakai untuk isian lain. Jangan buat request baru.')
    return row[0] if row else None


SELECT='SELECT id,revisi,nomor,nama,kategori,catatan,mode,tanggal_tiba,tanggal_siap,tanggal_mulai FROM lajur.aset_register'
NAMES=('id','revisi','nomor','nama','kategori','catatan','mode','tanggal_tiba','tanggal_siap','tanggal_mulai')


def get(conn,ident):
    row=conn.execute(SELECT+' WHERE id=%s',(ident,)).fetchone()
    return dict(zip(NAMES,row)) if row else None


def listing(conn,*,q='',status='semua',page=1,size=20):
    if type(page)is not int or not 1<=page<=100000 or size not in (10,20,50,100) or len(q)>160 or status not in ('semua','belum_tiba','belum_siap','siap','diretur'):
        raise Invalid('Filter register tidak sah.')
    with_returns=release62.formal(conn)and _return_projection_available(conn)
    where,args=_listing_filter(q,status,with_returns)
    total=conn.execute('SELECT count(*) FROM lajur.aset_register'+where,args).fetchone()[0]
    rows=conn.execute(SELECT+where+' ORDER BY lower(nama),id LIMIT %s OFFSET %s',(*args,size+1,(page-1)*size)).fetchall()
    items=[dict(zip(NAMES,r))for r in rows[:size]]
    _book_summaries(conn,items)
    return dict(items=items,more=len(rows)>size,total=total)


def _listing_filter(q,status,with_returns):
    returned="EXISTS(SELECT FROM lajur.retur_aset_efektif74 disposed WHERE disposed.aset_id=lajur.aset_register.id)"if with_returns else"FALSE"
    where=" WHERE strpos(lower(nomor||' '||nama||' '||kategori),lower(%s))>0 AND(%s='semua' OR(%s='belum_tiba' AND tanggal_tiba IS NULL) OR(%s='belum_siap' AND tanggal_tiba IS NOT NULL AND tanggal_siap IS NULL) OR(%s='siap' AND tanggal_siap IS NOT NULL) OR(%s='diretur'AND "+returned+"))AND(%s IN('semua','diretur')OR NOT("+returned+"))"
    return where,(q,status,status,status,status,status,status)


def history(conn,ident):
    return conn.execute('SELECT revisi,aksi,waktu,pengguna_id,sebelum,sesudah FROM lajur.audit_aset_register WHERE aset_id=%s ORDER BY revisi',(ident,)).fetchall()


def status(item):
    if item.get('disposed_return'):return ('Diretur','Aset telah diretur')
    return ('Belum tiba' if not item['tanggal_tiba'] else 'Belum siap digunakan' if not item['tanggal_siap'] else 'Siap digunakan',
            'Penyusutan belum ditentukan'if item['mode']=='belum_ditentukan'else'Tanpa Penyusutan' if item['mode']=='tanpa' else 'Belum Dimulai')


def _journal_matches(alias,debit,credit,machine,leg,source,*,recognition=False):
    """Static SQL fragments: public canonical source/number, not private audit."""
    # Only recognition66 may have a separate VAT leg. Depreciation and its
    # reversals keep the original exact two-line contract.
    gross=f"{alias}.jumlah";count='2';tax_guard=''
    if recognition:
        taxed=f"{alias}.snapshot->>'kontrak_ppn'='66'";unit=f"{alias}.snapshot->'ppn_unit'";vat=f"({unit}->>'ppn_masukan')::bigint"
        gross=f"CASE WHEN {taxed}THEN({unit}->>'bruto')::bigint ELSE {alias}.jumlah END"
        count=f"CASE WHEN {taxed}AND {vat}>0 THEN 3 ELSE 2 END"
        tax_guard=f"""AND({alias}.snapshot->>'kontrak_ppn'IS DISTINCT FROM'66'OR(
 {vat}>=0 AND({unit}->>'basis')::bigint={alias}.jumlah
 AND({unit}->>'bruto')::bigint={alias}.jumlah+{vat}
 AND({unit}->>'bruto')::bigint=({unit}->>'neto')::bigint+({unit}->>'ppn')::bigint
 AND({unit}->>'akun_aset',{unit}->>'akun_utang')=({debit},{credit})
 AND EXISTS(SELECT FROM lajur.pengakuan_unit_pembelian65 x JOIN lajur.peristiwa_pembelian_aset65 p
 ON(p.perusahaan_id,p.id,p.dokumen_id)=(x.perusahaan_id,x.peristiwa_id,x.dokumen_id)
 WHERE(x.perusahaan_id,x.pengakuan_anak,x.unit_id,x.basis)=({alias}.perusahaan_id,{alias}.id,({unit}->>'unit')::uuid,{alias}.jumlah)
 AND p.jenis='akui'AND p.snapshot->>'kontrak_ppn'='66'
 AND EXISTS(SELECT FROM jsonb_array_elements(p.snapshot->'basis_unit')b WHERE b={unit}))
 AND({vat}=0 OR(({unit}->>'akun_pajak')<>ALL(ARRAY[{debit},{credit},{unit}->>'akun_dp'])
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,{unit}->>'akun_pajak',{vat},0))))))"""
    return f"""EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.nomor_jurnal37 number
 ON(number.perusahaan_id,number.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)
 =({alias}.perusahaan_id,{alias}.jurnal_id,{alias}.tanggal,{alias}.permintaan_id,{alias}.pengguna_id,{alias}.id,1)
 AND(number.mesin,number.peristiwa_id,number.kaki)=('{machine}',{alias}.id,'{leg}')
 AND number.asal_jurnal IS NOT DISTINCT FROM {source}
 AND number.tahun=extract(year FROM j.tanggal)::integer AND number.urutan>0
 AND number.nomor='LJ-'||number.mesin||'-'||number.tahun::text||'-'||lpad(number.urutan::text,greatest(6,length(number.urutan::text)),'0')
 AND(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(j.perusahaan_id,j.id))={count}
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,{debit},{alias}.jumlah,0))
 AND EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)
 =(j.perusahaan_id,j.id,{credit},0,{gross})){tax_guard})"""


_RECOGNITION_VALID=_journal_matches('e',"e.snapshot->>'debit'","e.snapshot->>'kredit'",'AT','catat','NULL::uuid',recognition=True)
_ENTRY_VALID=_journal_matches('e',"e.snapshot->'binding'->'profil'->>'akun_beban'","e.snapshot->'binding'->'profil'->>'akun_akumulasi'",'SUSUT','catat','NULL::uuid')
_MIRROR_VALID=_journal_matches('r',"r.snapshot->'entry'->'snapshot'->'binding'->'profil'->>'akun_akumulasi'","r.snapshot->'entry'->'snapshot'->'binding'->'profil'->>'akun_beban'",'SUSUT','balik','r.asal_id')
BOOK_SUMMARY_SQL='''WITH acquisition AS(
 SELECT h.perusahaan_id,h.aset_id,h.id FROM lajur.perolehan_nonstok_kandidat h
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND h.aset_id=ANY(%s)),
 recognition AS(
 SELECT h.aset_id,count(*)AS n,sum(e.jumlah)AS amount,bool_and('''+_RECOGNITION_VALID+''')AS valid
 FROM acquisition h JOIN lajur.event_nonstok_kandidat e
 ON(e.perusahaan_id,e.perolehan_id,e.jenis)=(h.perusahaan_id,h.id,'akui')
 WHERE NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv WHERE(inv.perusahaan_id,inv.asal_id)=(e.perusahaan_id,e.id))
 GROUP BY h.aset_id),
 depreciation AS(
 SELECT e.aset_id,sum(e.jumlah)AS amount,bool_and('''+_ENTRY_VALID+''')AS valid
 FROM lajur.entry_susut_kandidat e WHERE e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND e.aset_id=ANY(%s)
 GROUP BY e.aset_id),
 reversed AS(
 SELECT r.aset_id,sum(r.jumlah)AS amount,
 bool_and(r.snapshot->'entry'=to_jsonb(e)AND r.jumlah=e.jumlah AND r.tanggal=e.tanggal AND('''+_MIRROR_VALID+'''))AS valid
 FROM lajur.koreksi_susut_kandidat r JOIN lajur.entry_susut_kandidat e
 ON(e.perusahaan_id,e.aset_id,e.id)=(r.perusahaan_id,r.aset_id,r.asal_id)
 WHERE r.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND r.aset_id=ANY(%s)GROUP BY r.aset_id)
 SELECT h.aset_id,h.id,coalesce(rec.n,0),rec.amount,coalesce(dep.amount,0)-coalesce(inv.amount,0),
 coalesce(rec.valid,false)AND coalesce(dep.valid,true)AND coalesce(inv.valid,true)
 FROM acquisition h LEFT JOIN recognition rec ON rec.aset_id=h.aset_id
 LEFT JOIN depreciation dep ON dep.aset_id=h.aset_id LEFT JOIN reversed inv ON inv.aset_id=h.aset_id'''


def _book_summaries(conn,items):
    """One bounded request: only IDs already selected in the server page window."""
    for item in items:
        item.update(acquisition_id=None,capitalized=None,recognized_amount=None,
                    depreciated_amount=None,book_value=None,book_verified=False,disposed_return=None)
    if not items or not release62.formal(conn):return
    ids=[item['id']for item in items];by_id={item['id']:item for item in items}
    for ident,acquisition,count,recognized,depreciated,valid in conn.execute(BOOK_SUMMARY_SQL,(ids,ids,ids)):
        recognized=int(recognized)if recognized is not None else None;depreciated=int(depreciated)
        item=by_id[ident];clean=count==1 and valid is True and 0<=depreciated<=recognized
        item.update(acquisition_id=acquisition,capitalized=False if count==0 else True if count==1 else None,
                    recognized_amount=recognized if count==1 else None,
                    depreciated_amount=depreciated if clean else None,
                    book_value=recognized-depreciated if clean else None,book_verified=clean)
    for item in items:
        if item['acquisition_id']is None:item['capitalized']=False

    if _return_projection_available(conn):_returned_book_values(conn,items)
    from . import aset_projection110
    if aset_projection110.present(conn):aset_projection110.project(conn,items)


def _return_projection_available(conn):
    # The caller has already verified the formal catalogue. Do not let a
    # partially installed successor silently fall back to the old book value.
    from . import financial_startup74
    if not financial_startup74.present(conn):return False
    row=conn.execute("SELECT to_regclass('lajur.retur_aset_efektif74')IS NOT NULL").fetchone()
    if row!=(True,):raise ValueError('Proyeksi retur aset belum terpasang lengkap; nilai buku ditahan.')
    return True


RETURN_SUMMARY_SQL='''SELECT aset_id,perolehan_id,retur_id,nomor_retur,versi_retur,
 revisi,tanggal,biaya_perolehan,akumulasi_dilepas,nilai_buku_dilepas,laba,ppn_dikembalikan
 FROM lajur.retur_aset_efektif74 WHERE aset_id=ANY(%s)'''


def _returned_book_values(conn,items):
    """A second bounded public projection; never a new balance or journal writer."""
    grouped={}
    for row in conn.execute(RETURN_SUMMARY_SQL,([item['id']for item in items],)):
        grouped.setdefault(row[0],[]).append(row)
    for item in items:
        rows=grouped.get(item['id'],[])
        if not rows:continue
        row=rows[0]
        _,acquisition,ident,number,version,revision,day,cost,accum,carrying,gain,vat=row
        clean=(len(rows)==1 and item.get('book_verified')is True
            and acquisition==item['acquisition_id'] and cost==item['recognized_amount']
            and accum==item['depreciated_amount'] and carrying==cost-accum
            and 0<=accum<=cost and gain>=0 and vat>=0)
        if not clean:
            item.update(book_value=None,book_verified=False,
                book_hold='Retur aset dan jurnal sumber belum cocok; nilai buku ditahan.')
            continue
        item.update(book_value=0,disposed_return=dict(id=ident,number=number,
            version=version,revision=revision,date=day,cost=cost,
            accumulated=accum,carrying=carrying,gain=gain,vat=vat))
