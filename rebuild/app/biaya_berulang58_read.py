"""Bounded company-scoped recurring expense reads; no identity changes or writes."""
from copy import deepcopy
from datetime import date
from decimal import Decimal
from uuid import UUID
from .biaya_berulang58_form import COMPAT
from .list_paging import offset as list_offset,sql as list_sql

STATUSES=('semua','aktif','dijeda','selesai','tertahan','dihentikan')


def _root(value):
    try:return str(UUID(str(value)))
    except(ValueError,TypeError,AttributeError):raise ValueError('Identitas jadwal tidak valid.')from None


def _rows(cursor):return [row[0]for row in cursor.fetchall()]


# Always match explicit tenant keys as well as authentic principal FORCE RLS.
LATEST="""
 SELECT j.* FROM lajur.jadwal_biaya_berulang58 j
 WHERE j.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 AND NOT EXISTS(SELECT FROM lajur.jadwal_biaya_berulang58 n
   WHERE(n.perusahaan_id,n.akar_id)=(j.perusahaan_id,j.akar_id)AND n.versi>j.versi)
"""
WORKER="""
 LEFT JOIN lajur.kesehatan_biaya_berulang58 h ON h.perusahaan_id=j.perusahaan_id
"""
LAST_DOCUMENT="""
 LEFT JOIN lajur.draf_dokumen_biaya d
   ON(d.perusahaan_id,d.id)=(j.perusahaan_id,(s.value->'pelaksanaan_terakhir'->>'dokumen_id')::uuid)
"""
STATE="""
 s.value || jsonb_build_object('worker',to_jsonb(h),
   'pelaksanaan_terakhir',CASE WHEN s.value->'pelaksanaan_terakhir'='null'::jsonb THEN NULL
     ELSE(s.value->'pelaksanaan_terakhir')||jsonb_build_object('nomor_dokumen',d.nomor)END)
"""


def listing(conn,q='',status='semua',page=1):
    if type(q)is not str or len(q)>100 or any(ord(c)<32 or 127<=ord(c)<=159 for c in q):raise ValueError('Pencarian jadwal tidak valid.')
    if type(status)is not str or status not in STATUSES:raise ValueError('Status jadwal tidak valid.')
    offset=list_offset(page)
    query="""
    WITH latest AS("""+LATEST+"""), filtered AS(
      SELECT j.* FROM latest j WHERE strpos(lower(j.nomor),lower(%s))>0 OR strpos(lower(j.referensi),lower(%s))>0
    ), scoped AS MATERIALIZED(
      SELECT j.*,lajur.status_biaya_berulang58(j.akar_id)state_value FROM filtered j
    ) SELECT """+STATE+"""
    FROM scoped j CROSS JOIN LATERAL(SELECT j.state_value value)s
    """+WORKER+LAST_DOCUMENT+"""
    WHERE(%s::text='semua'OR s.value->>'status'=%s::text)
    ORDER BY j.mulai DESC,j.akar_id LIMIT 101 OFFSET %s
    """
    return _rows(conn.execute(list_sql(query),(q.strip(),q.strip(),status,status,offset)))


def source(conn,root):
    row=conn.execute('SELECT to_jsonb(j)FROM lajur.jadwal_biaya_berulang58 j WHERE j.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND j.akar_id=%s::uuid ORDER BY j.versi DESC LIMIT 1',(_root(root),)).fetchone()
    return row[0]if row else None


def source_version(conn,root,revision):
    """Read exactly the user's basis; a missing version never becomes latest."""
    if type(revision)is not int or not 1<=revision<=2147483646:
        raise ValueError('Revisi dasar jadwal tidak valid.')
    query='''SELECT to_jsonb(j)FROM lajur.jadwal_biaya_berulang58 j
    WHERE j.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
      AND(j.akar_id,j.versi)=(%s::uuid,%s::integer)'''
    row=conn.execute(query,(_root(root),revision)).fetchone()
    return row[0]if row else None


def _current_labels(conn,result):
    """One bounded master lookup; labels are current, never historical evidence."""
    schedule=deepcopy(result.get('jadwal')or{})
    items=schedule.get('item')or[]
    if type(items)is not list or len(items)>40:raise ValueError('Rincian jadwal tidak valid.')
    result=dict(result,jadwal=schedule,labels_basis='master_saat_ini')
    if not items:return result
    contacts=list(dict.fromkeys(_root(item['penerima'])for item in items))
    accounts=list(dict.fromkeys(str(item['akun_beban'])for item in items))
    query='''WITH scope AS(SELECT perusahaan_id FROM lajur.konteks())
    SELECT coalesce((SELECT jsonb_object_agg(k.id::text,jsonb_build_object('nama',k.nama,'aktif',k.aktif))
      FROM lajur.kontak k CROSS JOIN scope
      WHERE k.perusahaan_id=scope.perusahaan_id AND k.id=ANY(%s::uuid[])),'{}'::jsonb),
      coalesce((SELECT jsonb_object_agg(r.kode,jsonb_build_object('nama',r.nama,'aktif',r.aktif))
      FROM lajur.rekening r CROSS JOIN scope
      WHERE r.perusahaan_id=scope.perusahaan_id AND r.kode=ANY(%s::text[])),'{}'::jsonb)'''
    tax_ids=list(dict.fromkeys(_root(item['pajak_id'])for item in items if item.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'and item.get('pajak_id')))
    params=(contacts,accounts)
    if tax_ids:
        query+=''',coalesce((SELECT jsonb_object_agg(p.id::text,jsonb_build_object('kode',p.kode,'nama',p.nama,'aktif',p.aktif))
          FROM lajur.pajak p CROSS JOIN scope
          WHERE p.perusahaan_id=scope.perusahaan_id AND p.id=ANY(%s::uuid[])),'{}'::jsonb)'''
        params=(*params,tax_ids)
    row=conn.execute(query,params).fetchone()
    contact_map,account_map=row[:2];tax_map=(row[2]or{})if tax_ids else{}
    contact_map=contact_map or{};account_map=account_map or{}
    for item in items:
        person=contact_map.get(str(item['penerima']))
        account=account_map.get(str(item['akun_beban']))
        item['nama_penerima']=(person['nama']+(' · nonaktif'if not person['aktif']else'')
                                if person else 'Penerima tidak tersedia · ID '+str(item['penerima']))
        item['penerima_aktif']=person['aktif']if person else None
        item['penerima_label_status']='aktif'if person and person['aktif']else'nonaktif'if person else'tidak_tersedia'
        item['akun_beban_label']=(str(item['akun_beban'])+' · '+account['nama']+(' · nonaktif'if not account['aktif']else'')
                                  if account else str(item['akun_beban'])+' · akun tidak tersedia')
        item['akun_beban_aktif']=account['aktif']if account else None
        item['akun_beban_label_status']='aktif'if account and account['aktif']else'nonaktif'if account else'tidak_tersedia'
        if item.get('mode_pajak','tanpa_pajak')!='tanpa_pajak':
            tax=tax_map.get(str(item.get('pajak_id')))
            item['pajak_label']=(tax['kode']+' · '+tax['nama']+(' · nonaktif'if not tax['aktif']else'')if tax else'Pajak tidak tersedia · ID '+str(item.get('pajak_id','—')))
            item['pajak_aktif']=tax['aktif']if tax else None
            item['pajak_label_status']='aktif'if tax and tax['aktif']else'nonaktif'if tax else'tidak_tersedia'
    return result


def state(conn,root):
    query='WITH latest AS('+LATEST+'''), filtered AS(
      SELECT j.* FROM latest j WHERE j.akar_id=%s::uuid
    ), scoped AS MATERIALIZED(
      SELECT j.*,lajur.status_biaya_berulang58(j.akar_id)state_value FROM filtered j
    ) SELECT '''+STATE+''',jsonb_build_object(
      'berhasil',counts.berhasil,'gagal',counts.gagal,'tertunda',NULL)
    FROM scoped j CROSS JOIN LATERAL(SELECT j.state_value value)s
    '''+WORKER+LAST_DOCUMENT+'''
    CROSS JOIN LATERAL(
      SELECT count(DISTINCT e.ordinal)FILTER(WHERE e.jenis='berhasil')berhasil,
        count(DISTINCT e.ordinal)FILTER(WHERE e.jenis='gagal'AND NOT EXISTS(
          SELECT FROM lajur.pelaksanaan_biaya_berulang58 ok
          WHERE(ok.perusahaan_id,ok.akar_id,ok.ordinal,ok.jenis)=(e.perusahaan_id,e.akar_id,e.ordinal,'berhasil')))gagal
      FROM lajur.pelaksanaan_biaya_berulang58 e
      WHERE(e.perusahaan_id,e.akar_id)=(j.perusahaan_id,j.akar_id)
    )counts'''
    row=conn.execute(query,(_root(root),)).fetchone()
    if not row:return None
    result=dict(row[0]);result['counts']=row[1]
    return _current_labels(conn,result)


def events(conn,root,page=1):
    offset=list_offset(page)
    query='''SELECT to_jsonb(e)||jsonb_build_object('nomor_dokumen',d.nomor,'nomor_jurnal',n.nomor)
    FROM lajur.pelaksanaan_biaya_berulang58 e
    LEFT JOIN lajur.draf_dokumen_biaya d ON(d.perusahaan_id,d.id)=(e.perusahaan_id,e.dokumen_id)
    LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(e.perusahaan_id,e.jurnal_id)
    WHERE e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND e.akar_id=%s::uuid
    ORDER BY e.waktu DESC,e.id LIMIT 101 OFFSET %s'''
    return _rows(conn.execute(list_sql(query),(_root(root),offset)))


def versions(conn,root,page=1):
    offset=list_offset(page)
    query='''SELECT to_jsonb(j)FROM lajur.jadwal_biaya_berulang58 j
    WHERE j.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND j.akar_id=%s::uuid
    ORDER BY j.versi DESC,j.id LIMIT 101 OFFSET %s'''
    return _rows(conn.execute(list_sql(query),(_root(root),offset)))


def _day(value):return value.isoformat()if type(value)is date else str(value)if value is not None else''


def values_from(row):
    """Reverse transport only: keep identities out and never mutate source JSON."""
    if type(row)is not dict:raise ValueError('Jadwal tidak tersedia.')
    items=[]
    for item in row.get('item')or[]:
        amount=item.get('jumlah','')
        if isinstance(amount,Decimal):amount=format(amount,'f')
        editable=dict(penerima=str(item.get('penerima','')),uraian=item.get('uraian',''),akun_beban=item.get('akun_beban',''),jumlah=str(amount),tag=deepcopy(item.get('tag')or[]),tempo_hari=str(item.get('tempo_hari','0')),**COMPAT)
        editable['mode_pajak']=item.get('mode_pajak','tanpa_pajak')
        if editable['mode_pajak']!='tanpa_pajak':editable.update(pajak_id=str(item.get('pajak_id','')),kredit_ppn=item.get('kredit_ppn',''))
        items.append(editable)
    return dict(mulai=_day(row.get('mulai')),interval_bulan=str(row.get('interval_bulan','1')),
                selesai=_day(row.get('selesai')),tanpa_akhir=''if row.get('selesai')is not None else'1',
                referensi=row.get('referensi',''),terapkan_tertunda='',items=items)
