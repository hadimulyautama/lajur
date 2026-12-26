"""Book posting contract adapter: only isolated synthetic fixture, no fiscal defaults."""
from . import aset_adapter62 as release62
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

def review_preview(c,asset):return c.execute(release62.sql(c,'SELECT lajur.snapshot_review_susut_kandidat(%s)'),(asset,)).fetchone()[0]
def posting_preview(c,asset,month):
    return c.execute(release62.sql(c,"SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_susut_posting_kandidat(%s,%s)s)x"),(asset,month)).fetchone()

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
    if action=='review'and(not release62.token(v['kebijakan'],'garis_lurus_bulan_penuh','fixture_garis_lurus_bulan_penuh')or any(not release62.token(v[k],'ditinjau','ditinjau_fixture')for k in('konfirmasi_tanggal','konfirmasi_aktivasi'))):
        raise Invalid('Tinjau konvensi, tanggal efektif dan aktivasi secara eksplisit sebelum menyimpan.')
    return v

def save_review(c,asset,v):return c.execute(release62.sql(c,'SELECT lajur.review_susut_fixture(%s,%s,%s,%s)'),(asset,UUID(v['event']),UUID(v['permintaan']),Jsonb({k:v[k]for k in REVIEW_FIELDS}))).fetchone()[0]
def post(c,asset,v):return c.execute(release62.sql(c,'SELECT lajur.posting_susut_fixture(%s,%s,%s,%s,%s)'),(asset,period(v['periode']),UUID(v['event']),UUID(v['permintaan']),v['fingerprint'])).fetchone()[0]


def actual(c,asset):
    rows=[r[0]for r in c.execute('SELECT to_jsonb(e)FROM lajur.entry_susut_kandidat e WHERE aset_id=%s ORDER BY periode',(asset,))]
    return dict(rows=rows,total=sum(r['jumlah']for r in rows))

def _read_header_proof(c,ident,formal):
    if formal:
        query="SELECT to_jsonb(j),(SELECT to_jsonb(n)FROM lajur.nomor_jurnal37 n WHERE(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id))FROM lajur.jurnal j WHERE j.id=%s"
    else:
        query="SELECT to_jsonb(j),(SELECT to_jsonb(ap)FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id))FROM lajur.jurnal j WHERE j.id=%s"
    header=c.execute(query,(ident,)).fetchone()
    return header if header else(None,None)



def journal_proofs(c,idents,formal):
    """Read the same per-journal proof in two bounded round trips, not2×entries.

    The scalar proof subquery deliberately retains its original zero/multiple-row
    behavior. No balance is cached; RLS and each exact-leg check still apply.
    """
    ids=list(dict.fromkeys(UUID(str(ident))for ident in idents))
    if not ids:return {},{}
    if formal:
        query="SELECT j.id,to_jsonb(j),(SELECT to_jsonb(n)FROM lajur.nomor_jurnal37 n WHERE(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id))FROM lajur.jurnal j WHERE j.id=ANY(%s::uuid[])"
    else:
        query="SELECT j.id,to_jsonb(j),(SELECT to_jsonb(ap)FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id))FROM lajur.jurnal j WHERE j.id=ANY(%s::uuid[])"
    headers={}
    for ident,header,proof in c.execute(query,(ids,)).fetchall():
        if ident in headers:raise Invalid('Bukti jurnal tidak tunggal.')
        headers[ident]=(header,proof)
    lines={}
    for ident,account,debit,credit in c.execute('SELECT jurnal_id,akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=ANY(%s::uuid[])ORDER BY jurnal_id,urutan',(ids,)).fetchall():
        lines.setdefault(ident,[]).append((account,debit,credit))
    return headers,lines


def _same_header(header,entry):
    try:
        return bool(header and header['perusahaan_id']==entry['perusahaan_id']and header['id']==entry['jurnal_id']==entry['id']and header['tanggal']==entry['tanggal']and header['permintaan_id']==entry['permintaan_id']and header['diposting_oleh']==entry['pengguna_id']and header['draf_id']==entry['id']and header['revisi_draf']==1)
    except(KeyError,TypeError):return False


def _number_matches(number,entry,machine,leg,source=None):
    required={'perusahaan_id','jurnal_id','nomor','mesin','tahun','urutan','peristiwa_id','kaki','asal_jurnal'}
    if type(number)is not dict or not required.issubset(number):return False
    try:
        year=book.day(entry['tanggal']).year;ordinal=number['urutan']
        return bool(type(ordinal)is int and ordinal>0 and type(number['tahun'])is int and number['tahun']==year
            and number['perusahaan_id']==entry['perusahaan_id']and number['jurnal_id']==entry['jurnal_id']==entry['id']
            and number['mesin']==machine and number['peristiwa_id']==entry['id']and number['kaki']==leg and number['asal_jurnal']==source
            and number['nomor']=='LJ-'+machine+'-'+str(year)+'-'+str(ordinal).zfill(6))
    except(KeyError,TypeError,ValueError):return False


def _audit_matches(audit,entry):
    try:return bool(audit and audit['pengguna_id']==entry['pengguna_id']and audit['perusahaan_id']==entry['perusahaan_id']and audit['jurnal_id']==entry['id'])
    except(KeyError,TypeError):return False


def reconciliation(c,asset):
    state=book.facts(c,asset);held=None
    try:estimate=book.preview(state)
    except Invalid as exc:estimate=None;held=str(exc)
    actuals=actual(c,asset);expected={r['periode']:r['jumlah']for r in estimate['baris']}if estimate else{}
    formal=release62.formal(c);journals=[];gl_total=0
    headers,all_lines=journal_proofs(c,[e['id']for e in actuals['rows']],formal)
    for e in actuals['rows']:
        ident=UUID(e['id']);amount=e['jumlah'];profile=e['snapshot']['binding']['profil']
        lines=all_lines.get(ident,[])
        j,proof=headers.get(ident,(None,None))
        same_header=_same_header(j,e)and(_number_matches(proof,e,'SUSUT','catat')if formal else _audit_matches(proof,e))
        exact_lines=len(lines)==2 and sorted(lines)==sorted([(profile['akun_beban'],amount,0),(profile['akun_akumulasi'],0,amount)])
        debit=sum(r[1]for r in lines);credit=sum(r[2]for r in lines);matched=expected.get(e['periode'][:7])==amount
        verified=same_header and exact_lines and debit==credit==amount
        if verified:gl_total+=debit
        journal=dict(periode=e['periode'][:7],tanggal=e['tanggal'],jumlah=amount,jurnal=ident,review=UUID(e['review_id']),waktu=e['waktu'],baris=lines,seimbang=verified,cocok_jadwal=matched)
        journal['header_sumber_sesuai'if formal else'header_audit_sesuai']=same_header
        if formal:journal['nomor_jurnal']=proof.get('nomor')if type(proof)is dict else None
        journals.append(journal)
    clean=not held and all(j['seimbang']and j['cocok_jadwal']for j in journals)and gl_total==actuals['total']
    result=dict(held=held,state=state,estimate=estimate,actual=actuals,journals=journals,clean=clean,gl_total=gl_total if clean else None,nilai_buku_aktual=state['plan']['basis']-gl_total if state['plan']and clean else None)

    if c.execute("SELECT to_regclass('lajur.koreksi_susut_kandidat')IS NOT NULL").fetchone()[0]:
        from . import aset_susut_koreksi,aset_susut_koreksi_gate
        if not aset_susut_koreksi_gate.local_ready(c):raise Invalid('Katalog koreksi berubah; rekonsiliasi ditahan.')
        result=aset_susut_koreksi.apply_reversals(c,asset,result)
    if formal and not state['plan']:
        # A verified acquisition exists independently of schedule activation.
        # Reuse the bounded public proof (AT header/number/exact legs plus net
        # SUSUT/mirrors); a source option or its amount alone proves nothing.
        from . import aset_register
        summary={'id':asset};aset_register._book_summaries(c,[summary])
        recognized=summary.get('recognized_amount');depreciated=summary.get('depreciated_amount')
        source_ok=(summary.get('book_verified')is True and summary.get('capitalized')is True
            and type(recognized)is int and recognized>0 and type(depreciated)is int
            and 0<=depreciated<=recognized and depreciated==result['actual']['total'])
        result['clean']=result['clean']and source_ok
        result['gl_total']=result['actual']['total']if result['clean']else None
        result['nilai_buku_aktual']=summary['book_value']if result['clean']else None
        result['disposed_return']=summary.get('disposed_return')
        if not source_ok and not result['held']:
            result['held']='Pengakuan aset atau saldo jurnal belum terverifikasi; nilai buku ditahan.'
    if formal and state['plan']:
        from . import aset_register
        if aset_register._return_projection_available(c):
            summary={'id':asset};aset_register._book_summaries(c,[summary])
            _reconcile_return_book(result,summary)
    return result


def book_state(c,asset):
    """Asset-level journals next to the canonical book, never one for the other.

    An adjusted asset's value moves with its revisions, so subtracting the old
    asset-level entries from the first recognition is not its current value.
    """
    from . import aset_projection110 as projection
    result=reconciliation(c,asset);book=projection.canonical(c,asset);result['book']=book
    if book is None:return result
    result['nilai_buku_aktual']=book['book_value']if result['clean']and book['book_verified']else None
    if not book['book_verified']and not result['held']:
        result['held']=('Ada sumber perbaikan yang belum direkonsiliasi; nilai buku ditahan.'if book.get('pending_adjustment_source_count',0)>0
            else'Pengakuan aset atau saldo jurnal belum terverifikasi; nilai buku ditahan.')
    return result


def _reconcile_return_book(result,summary):
    # Preserve the original depreciation and its mirrors; disposition is a
    # separate canonical journal effect, not extra depreciation.
    same=(summary.get('book_verified')is True
        and summary.get('recognized_amount')==result['state']['plan']['basis']
        and summary.get('depreciated_amount')==result['actual']['total'])
    result['clean']=result['clean']and same
    result['nilai_buku_aktual']=summary.get('book_value')if result['clean']else None
    result['disposed_return']=summary.get('disposed_return')if same else None
    if not same:
        result['gl_total']=None
        result['held']=result.get('held')or'Retur aset dan jurnal sumber belum cocok; nilai buku ditahan.'
