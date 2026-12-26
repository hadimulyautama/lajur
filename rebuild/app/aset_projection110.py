"""Bounded successor-aware READ adapter for existing register list/detail.

Uses existing public62 only, with the actual principal's RR/RO snapshot. Native
source/ledger/tenant guard is authoritative. No private GRANT, balance writer,
startup flag, fake registry, clock or fallback to an obsolete verified balance.
"""
from uuid import UUID
import psycopg
from . import period_control_startup as successor
MAX_MINOR=100_000_000_000_000
PRESENT_SQL="SELECT to_regprocedure('lajur.kontrak_penyesuaian_aset()')IS NOT NULL"
PAGE_SQL='''WITH scope AS MATERIALIZED(
 SELECT k.perusahaan_id FROM lajur.konteks()k
), targets AS MATERIALIZED(
 SELECT a.id,h.id acquisition_id,s.perusahaan_id company_id
 FROM scope s JOIN lajur.aset_register a ON a.perusahaan_id=s.perusahaan_id
 JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id)
 WHERE a.id=ANY(%s::uuid[])
), books AS MATERIALIZED(
 SELECT t.*,lajur.snapshot_perolehan_aset62(t.acquisition_id,NULL::uuid,'buku_penyesuaian','{}'::jsonb,NULL::uuid)b FROM targets t
)SELECT id,acquisition_id,company_id,jsonb_build_object(
 'company',b->'company','asset',b->'asset','version',b->'version',
 'cost',b->'cost','accumulated',b->'accumulated','book_value',b->'book_value',
 'book_verified',b->'book_verified','pending_source_count',b->'pending_source_count',
 'pending_source_minor',b->'pending_source_minor','work_in_progress_count',b->'work_in_progress_count')
 FROM books ORDER BY id'''

class ProjectionUnavailable(ValueError):pass

def _bad():return ProjectionUnavailable('Nilai buku aset belum dapat direkonsiliasi; angka lama tidak digunakan sebagai pengganti.')
def present(conn):
    # Same unallocated combined build pin as period control; no env/clock flag.
    # The final sealed build must require this reader, never fall back to the
    # old projection if its canonical successor is missing or rejects proof.
    if not successor.compiled_contract():return False
    if conn.execute(PRESENT_SQL).fetchone()!=(True,):raise _bad()
    return True
def _amount(value):
    if type(value)is not int or not 0<=value<=MAX_MINOR:raise _bad()
    return value
def _count(value):
    if type(value)is not int or not 0<=value<=2**63-1:raise _bad()
    return value

def project(conn,items):
    """One statement for the already-selected page, not per-row round trips.

    Server work includes canonical per-asset proof; native 20/100-row timing is
    not available yet and remains a gate. Never describe this as a perf win.
    """
    if type(items)is not list or len(items)>100:raise _bad()
    ids=[item.get('id')for item in items]
    if any(type(i)is not UUID for i in ids)or len(set(ids))!=len(ids):raise _bad()
    eligible=[i for i in items if i.get('capitalized')is True and i.get('mode')in('dengan','tanpa')and not i.get('disposed_return')]
    if not eligible:return
    expected={i['id']:i for i in eligible};found={}
    for ident,acquisition,company,b in conn.execute(PAGE_SQL,([i['id']for i in eligible],)):
        if any(type(x)is not UUID for x in (ident,acquisition,company))or ident not in expected or ident in found or type(b)is not dict:raise _bad()
        item=expected[ident]
        if acquisition!=item.get('acquisition_id')or b.get('asset')!=str(ident)or b.get('company')!=str(company):raise _bad()
        revision=_count(b.get('version'));cost=_amount(b.get('cost'));accum=_amount(b.get('accumulated'));value=_amount(b.get('book_value'))
        if revision>999 or cost-accum!=value or type(b.get('book_verified'))is not bool:raise _bad()
        count=_count(b.get('pending_source_count'));work=_count(b.get('work_in_progress_count'));pending=b.get('pending_source_minor')
        if type(pending)is not str or not pending.isascii()or not pending.isdigit()or len(pending)>100:raise _bad()
        pending=int(pending)
        if(count==0 and pending!=0)or b['book_verified']!=(count==0):raise _bad()
        found[ident]=dict(adjustment_revision=revision,pending_adjustment_source_count=count,pending_adjustment_source_minor=pending,adjustment_work_count=work,book_verified=b['book_verified'],
          recognized_amount=cost if b['book_verified']else None,depreciated_amount=accum if b['book_verified']else None,book_value=value if b['book_verified']else None)
    if set(found)!=set(expected):raise _bad()
    # Publish no partial page when one response is foreign/missing/inconsistent.
    for ident,value in found.items():expected[ident].update(value)

def label(item):
    if item.get('pending_adjustment_source_count',0)>0:return 'Sumber perbaikan perlu direkonsiliasi'
    if item.get('adjustment_revision',0)>0:return 'Tanpa Penyusutan'if item['mode']=='tanpa'else'Jadwal per komponen'
    return None


# What the canonical guard raises when a book cannot be proven. Lost access,
# timeouts and connection failures are not evidence about a book: they surface.
REFUSED=(ValueError,psycopg.errors.NoDataFound,psycopg.errors.TooManyRows,psycopg.errors.InvalidParameterValue)
COMPONENT_SQL='''WITH book AS MATERIALIZED(
 SELECT lajur.snapshot_perolehan_aset62(%s,NULL::uuid,'buku_penyesuaian','{}'::jsonb,NULL::uuid)b
)SELECT c->>'name',(c->>'cost')::bigint,(c->>'accumulated')::bigint,(c->>'months')::integer,(c->>'posted_months')::integer,
 (c->>'start')::date,(c->>'stop')::date,
 CASE WHEN c->>'start'IS NOT NULL AND(c->>'posted_months')::integer<(c->>'months')::integer
  THEN lajur.tanggal_susut63((c->>'start')::date,(c->>'posted_months')::integer+1)END
 FROM book,jsonb_array_elements(b->'components')c ORDER BY lower(c->>'name'),c->>'id\''''
COMPONENT=('name','cost','accumulated','months','posted_months','start','stop','next')

def canonical(conn,ident):
    """The same proven book Detail Aset and Penyesuaian show, for one asset.

    None while this contract is not part of the build. An unproven book keeps no
    amount and no revision, so callers can neither show an older figure nor
    assume that the asset-level schedule still applies.
    """
    if not present(conn):return None
    from . import aset_register as register
    item=register.get(conn,ident)
    if not item:return None
    try:
        with conn.transaction():
            register._book_summaries(conn,[item]);item['components']=[]
            if item.get('adjustment_revision',0)>0:
                item['components']=[dict(zip(COMPONENT,row))for row in conn.execute(COMPONENT_SQL,(item['acquisition_id'],))]
                if not item['components']:raise _bad()
    except REFUSED:
        item.update(recognized_amount=None,depreciated_amount=None,book_value=None,book_verified=False,
            adjustment_revision=None,components=[],unreadable=True)
    return item

def by_component(book):return bool(book and(book.get('adjustment_revision')or 0)>0)

def component_state(c):
    if c['stop']:return 'Dihentikan'
    if c['start']is None:return 'Belum dimulai'
    return 'Selesai'if c['posted_months']>=c['months']else'Terjadwal'
