"""Book posting contract adapter: only isolated synthetic fixture, no fiscal defaults."""
import re
from datetime import date
from uuid import UUID
from psycopg.types.json import Jsonb
from . import aset_susut as book
Invalid=book.Invalid
REVIEW_FIELDS=('alasan','fingerprint','kebijakan','konfirmasi_aktivasi','konfirmasi_tanggal','referensi','revisi')

def period(value):
    if not isinstance(value,str)or not re.fullmatch(r'[0-9]{4}-[0-9]{2}',value):raise Invalid('Periode YYYY-MM eksplisit wajib.')
    return book.day(value+'-01')

def review_preview(c,asset):return c.execute('SELECT lajur.snapshot_review_susut_kandidat(%s)',(asset,)).fetchone()[0]
def posting_preview(c,asset,month):
    return c.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_susut_posting_kandidat(%s,%s)s)x",(asset,month)).fetchone()

def parse(form,action):
    fields=REVIEW_FIELDS if action=='review'else('periode','fingerprint')if action=='posting'else None
    if fields is None:raise Invalid('Tindakan tidak tersedia.')
    pairs=list(form.multi_items());v=dict(pairs)
    if len(v)!=len(pairs)or set(v)!=set(('csrf','company','event','permintaan',*fields))or any(not isinstance(x,str)or len(x)>300 for x in v.values()):raise Invalid('Field tindakan tidak sesuai.')
    try:
        for k in('company','event','permintaan'):v[k]=str(UUID(v[k]))
        if action=='posting':period(v['periode'])
    except(ValueError,TypeError):raise Invalid('Identitas/periode tidak sah.')from None
    if not re.fullmatch(r'[0-9a-f]{64}',v['fingerprint']):raise Invalid('Fingerprint wajib.')
    return v

def save_review(c,asset,v):return c.execute('SELECT lajur.review_susut_fixture(%s,%s,%s,%s)',(asset,UUID(v['event']),UUID(v['permintaan']),Jsonb({k:v[k]for k in REVIEW_FIELDS}))).fetchone()[0]
def post(c,asset,v):return c.execute('SELECT lajur.posting_susut_fixture(%s,%s,%s,%s,%s)',(asset,period(v['periode']),UUID(v['event']),UUID(v['permintaan']),v['fingerprint'])).fetchone()[0]


def actual(c,asset):
    rows=[r[0]for r in c.execute('SELECT to_jsonb(e)FROM lajur.entry_susut_kandidat e WHERE aset_id=%s ORDER BY periode',(asset,))]
    return dict(rows=rows,total=sum(r['jumlah']for r in rows))

def reconciliation(c,asset):
    state=book.facts(c,asset);held=None
    try:estimate=book.preview(state)
    except Invalid as exc:estimate=None;held=str(exc)
    actuals=actual(c,asset);expected={r['periode']:r['jumlah']for r in estimate['baris']}if estimate else{}
    journals=[];gl_total=0
    for e in actuals['rows']:
        ident=UUID(e['id']);amount=e['jumlah'];profile=e['snapshot']['binding']['profil']
        lines=c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(ident,)).fetchall()
        header=c.execute('SELECT to_jsonb(j),(SELECT to_jsonb(ap)FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id))FROM lajur.jurnal j WHERE j.id=%s',(ident,)).fetchone()
        j,ap=header if header else(None,None)
        same_header=bool(j and ap and j['perusahaan_id']==e['perusahaan_id']and j['id']==e['jurnal_id']==e['id']and j['tanggal']==e['tanggal']and j['permintaan_id']==e['permintaan_id']and j['diposting_oleh']==e['pengguna_id']and j['draf_id']==e['id']and j['revisi_draf']==1 and ap['pengguna_id']==e['pengguna_id']and ap['perusahaan_id']==e['perusahaan_id']and ap['jurnal_id']==e['id'])
        exact_lines=len(lines)==2 and sorted(lines)==sorted([(profile['akun_beban'],amount,0),(profile['akun_akumulasi'],0,amount)])
        debit=sum(r[1]for r in lines);credit=sum(r[2]for r in lines);matched=expected.get(e['periode'][:7])==amount
        verified=same_header and exact_lines and debit==credit==amount
        if verified:gl_total+=debit
        journals.append(dict(periode=e['periode'][:7],tanggal=e['tanggal'],jumlah=amount,jurnal=ident,review=UUID(e['review_id']),waktu=e['waktu'],baris=lines,seimbang=verified,cocok_jadwal=matched,header_audit_sesuai=same_header))
    clean=not held and all(j['seimbang']and j['cocok_jadwal']for j in journals)and gl_total==actuals['total']
    result=dict(held=held,state=state,estimate=estimate,actual=actuals,journals=journals,clean=clean,gl_total=gl_total if clean else None,nilai_buku_aktual=state['plan']['basis']-gl_total if state['plan']and clean else None)

    if c.execute("SELECT to_regclass('lajur.koreksi_susut_kandidat')IS NOT NULL").fetchone()[0]:
        from . import aset_susut_koreksi,aset_susut_koreksi_gate
        if not aset_susut_koreksi_gate.local_ready(c):raise Invalid('Katalog koreksi berubah; rekonsiliasi ditahan.')
        return aset_susut_koreksi.apply_reversals(c,asset,result)
    return result
