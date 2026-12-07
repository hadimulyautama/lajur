"""Isolated first-stage nonstock acquisition contract candidate; no stock/HPP engine.

Only explicit synthetic principal scope is supported. Unknown tax/charges and
pre-arrival invoices fail closed. Canonical PostgreSQL posting/reversal owns GL.
"""
from uuid import UUID
from psycopg.types.json import Jsonb
from .jurnal import nilai_minor,JurnalTidakValid
from .isian_tanggal import parse as parse_date

BASE='/pembelian-aset'
FIELDS={
 'dp':('tanggal','jumlah','akun_kas','bukti'),
 'akui':('tanggal','jumlah','nomor_tagihan','tanggal_tagihan','bukti','scope_pajak','bunga','biaya','penerimaan_id'),
 'alokasi':('tanggal','jumlah','bukti','dp_sumber'),
 'bayar':('tanggal','jumlah','akun_kas','bukti'),
 'balik':('bukti',),
}
COMMON=('csrf','company','permintaan','fingerprint','event','asal')

class Invalid(ValueError):pass


def parse(form,action):
    if action not in FIELDS:raise Invalid('Tindakan nonstok tidak tersedia.')
    pairs=list(form.multi_items());expected=set(COMMON+FIELDS[action]+('aksi',))
    if len(pairs)!=len(expected) or {k for k,v in pairs}!=expected or any(type(v)is not str for k,v in pairs):
        raise Invalid('Field tidak sesuai atau berulang; jadwal buku/fiskal tidak diterima.')
    values=dict(pairs)
    try:
        for key in ('company','permintaan','event'):values[key]=str(UUID(values[key]))
        if action=='balik':values['asal']=str(UUID(values['asal']))
        elif values['asal']:raise ValueError
        if values['aksi']not in ('pratinjau','simpan'):raise ValueError
    except ValueError:raise Invalid('Identitas permintaan tidak sesuai.')from None
    payload={k:values[k].strip() for k in FIELDS[action]}
    for k,v in payload.items():
        if len(v)>240 or any(ord(c)<32 or 127<=ord(c)<=159 for c in v):raise Invalid('Periksa isian '+k+'.')
    if not payload['bukti']:raise Invalid('Referensi bukti kejadian wajib.')
    try:
        for k in ('tanggal','tanggal_tagihan'):
            if k in payload:payload[k]=parse_date(payload[k]).isoformat()
        if 'jumlah'in payload:
            amount=nilai_minor(payload['jumlah'].replace(',','.'))
            if amount<1:raise ValueError
            payload['jumlah']=str(amount)
        if 'penerimaan_id'in payload:payload['penerimaan_id']=str(UUID(payload['penerimaan_id']))
        if 'dp_sumber'in payload:payload['dp_sumber']=str(UUID(payload['dp_sumber']))
    except (ValueError,JurnalTidakValid):raise Invalid('Periksa tanggal dan nominal rupiah exact dua desimal tanpa pemisah ribuan.')from None
    return values,payload


def preview(conn,ident,values,payload,action):
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_nonstok_kandidat(%s,%s,%s,%s,%s)s)x",
      (ident,UUID(values['event']),action,Jsonb(payload),UUID(values['asal'])if values['asal']else None)).fetchone()


def known(conn,ident,actor,values,payload,action):
    expected=dict(perolehan=str(ident),event=values['event'],aksi=action,data=payload,asal=values['asal']or None,fingerprint=values['fingerprint'])
    row=conn.execute('SELECT id,pengguna_id,payload FROM lajur.event_nonstok_kandidat WHERE permintaan_id=%s',(UUID(values['permintaan']),)).fetchone()
    if row and(str(row[1])!=str(actor)or row[2]!=expected):raise Invalid('Request sudah dipakai untuk isian lain. Pertahankan hasil asli.')
    return row[0]if row else None


def store(conn,ident,values,payload,action):
    return conn.execute('SELECT lajur.simpan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s)',
      (ident,UUID(values['event']),UUID(values['permintaan']),action,Jsonb(payload),UUID(values['asal'])if values['asal']else None,values['fingerprint'])).fetchone()[0]


def detail(conn,ident):
    r=conn.execute('''SELECT h.id,h.aset_id,h.pemasok_id,h.jenis,h.tanggal_pesanan,h.referensi,h.nomor_tagihan,h.tanggal_tagihan,
 a.nama,a.tanggal_tiba,a.tanggal_siap,a.tanggal_mulai,a.mode,k.nama,lajur.saldo_nonstok_kandidat(h.id)
 FROM lajur.perolehan_nonstok_kandidat h JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(h.perusahaan_id,h.aset_id)
 JOIN lajur.kontak k ON(k.perusahaan_id,k.id)=(h.perusahaan_id,h.pemasok_id)WHERE h.id=%s''',(ident,)).fetchone()
    if not r:return None
    result=dict(zip(('id','aset','pemasok','jenis','tanggal_pesanan','referensi','invoice','invoice_day','nama','tiba','siap','start','mode','supplier','saldo'),r))
    from .pembelian_bayar import choices as cash_choices
    result['cash_choices']=cash_choices(conn)['items']
    result['dp_choices']=conn.execute("""SELECT e.id,e.bisnis,e.tanggal,e.jumlah-coalesce((SELECT sum(z.jumlah)FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.dp_id,z.jenis)=(e.perusahaan_id,e.id,'alokasi')AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv WHERE(inv.perusahaan_id,inv.asal_id)=(z.perusahaan_id,z.id))),0)available
 FROM lajur.event_nonstok_kandidat e WHERE e.perolehan_id=%s AND e.jenis='dp'AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv WHERE(inv.perusahaan_id,inv.asal_id)=(e.perusahaan_id,e.id))ORDER BY e.tanggal,e.id""",(ident,)).fetchall()
    result['proof_choices']=conn.execute("SELECT b.id,b.nomor,b.tanggal_serah_terima,a.revisi FROM lajur.bukti_penerimaan_aset_kandidat b JOIN LATERAL(SELECT e.* FROM lajur.audit_penerimaan_aset_kandidat e WHERE(e.perusahaan_id,e.bukti_id)=(b.perusahaan_id,b.id)ORDER BY revisi DESC LIMIT 1)a ON true WHERE b.perolehan_id=%s AND a.status='diterima'AND a.payload->'data'->>'penguasaan'='terverifikasi_skenario' ORDER BY b.nomor,b.id",(ident,)).fetchall()
    result['recognized_proof']=conn.execute("SELECT e.penerimaan_id,b.nomor,a.revisi FROM lajur.event_nonstok_kandidat e JOIN lajur.bukti_penerimaan_aset_kandidat b ON(b.perusahaan_id,b.id)=(e.perusahaan_id,e.penerimaan_id)JOIN lajur.audit_penerimaan_aset_kandidat a ON(a.perusahaan_id,a.id)=(e.perusahaan_id,e.penerimaan_audit_id) WHERE e.perolehan_id=%s AND e.jenis='akui'AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(e.perusahaan_id,e.id))",(ident,)).fetchone()
    result['events']=conn.execute('SELECT id,jenis,asal_id,tanggal,jumlah,bisnis,jurnal_id FROM lajur.event_nonstok_kandidat WHERE perolehan_id=%s ORDER BY waktu,id',(ident,)).fetchall()
    return result
