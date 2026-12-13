"""Read-only, partial cash-flow classification from canonical source provenance.

No HTTP input, mutable classification, schema, grants or new account policy.
Historical private71/47 allocations remain unavailable until an official reader
projection is reviewed. A document label is never accepted as source evidence.
"""
from dataclasses import dataclass
import hashlib,json
from uuid import UUID
from psycopg.pq import TransactionStatus
from . import arus_kas as cash,financial_startup74 as financial,pajak_pasangan_startup as schema75

RULESET='canonical-cash-provenance108-v1'
CATEGORIES=('operating','investing','financing','unmapped','internal')
# These relations already have public A/B SELECT contracts; no private71 reads.
RELATIONS=('lajur.pembayaran_pembelian','lajur.tagihan_pembelian65',
           'lajur.peristiwa_penerimaan_jasa','lajur.terima_faktur_jasa')
CAPABILITIES="SELECT name,CASE WHEN to_regclass(name)IS NULL THEN false ELSE has_table_privilege(name,'SELECT')END FROM unnest(%s::text[])n(name)"

# Every claim is joined to its actual canonical cash-account journal leg.
# Parameter journal IDs come only from the same read-only report snapshot.
PAYMENTS="""WITH source AS(
 SELECT p.perusahaan_id,p.jurnal_id,p.id record_id,p.tagihan_id document_id,
 'supplier_payment27'::text family,i.jenis economic_kind,p.akun_kas cash_account,
 CASE WHEN p.jenis='balik'THEN p.jumlah ELSE 0 END::numeric expected_debit,
 CASE WHEN p.jenis='bayar'THEN p.jumlah ELSE 0 END::numeric expected_credit,p.jenis action
 FROM lajur.pembayaran_pembelian p JOIN lajur.tagihan_pembelian65 i
 ON(i.perusahaan_id,i.id)=(p.perusahaan_id,p.tagihan_id)
 JOIN lajur.jurnal j ON(j.perusahaan_id,j.id,j.tanggal)=(p.perusahaan_id,p.jurnal_id,p.tanggal)
 AND j.diposting_pada IS NOT NULL
 WHERE p.perusahaan_id=%(company)s AND p.jurnal_id=ANY(%(journals)s::uuid[])
 AND p.jenis IN('bayar','balik')
)SELECT s.perusahaan_id,s.jurnal_id,s.record_id,s.document_id,s.family,s.economic_kind,s.cash_account,
 s.expected_debit,s.expected_credit,coalesce(sum(b.debit),0),coalesce(sum(b.kredit),0),s.action
 FROM source s LEFT JOIN lajur.baris_jurnal b
 ON(b.perusahaan_id,b.jurnal_id,b.akun)=(s.perusahaan_id,s.jurnal_id,s.cash_account)
 GROUP BY s.perusahaan_id,s.jurnal_id,s.record_id,s.document_id,s.family,s.economic_kind,s.cash_account,s.expected_debit,s.expected_credit,s.action"""

def _receipts_query(relation):
    if relation not in('lajur.peristiwa_penerimaan_jasa','lajur.terima_faktur_jasa'):raise ValueError('Reader sumber tidak dikenal.')
    return """WITH source AS(
 SELECT r.perusahaan_id,r.jurnal_id,r.jurnal_id record_id,r.faktur_id document_id,
 'service_receipt12'::text family,'service_customer'::text economic_kind,r.akun_kas cash_account,
 greatest(r.jumlah,0)::numeric expected_debit,greatest(-r.jumlah,0)::numeric expected_credit,
 CASE WHEN r.jumlah<0 THEN 'balik'ELSE'terima'END action
 FROM """+relation+""" r JOIN lajur.jurnal j ON(j.perusahaan_id,j.id,j.tanggal)=(r.perusahaan_id,r.jurnal_id,r.tanggal)
 AND j.diposting_pada IS NOT NULL WHERE r.perusahaan_id=%(company)s AND r.jurnal_id=ANY(%(journals)s::uuid[])
 )SELECT s.perusahaan_id,s.jurnal_id,s.record_id,s.document_id,s.family,s.economic_kind,s.cash_account,
 s.expected_debit,s.expected_credit,coalesce(sum(b.debit),0),coalesce(sum(b.kredit),0),s.action
 FROM source s LEFT JOIN lajur.baris_jurnal b
 ON(b.perusahaan_id,b.jurnal_id,b.akun)=(s.perusahaan_id,s.jurnal_id,s.cash_account)
 GROUP BY s.perusahaan_id,s.jurnal_id,s.record_id,s.document_id,s.family,s.economic_kind,s.cash_account,s.expected_debit,s.expected_credit,s.action"""

@dataclass(frozen=True)
class Proof:
    company:UUID
    journal:UUID
    record:UUID
    document:UUID
    family:str
    economic_kind:str
    cash_account:str
    debit:int
    credit:int
    ledger_debit:int
    ledger_credit:int
    action:str
    @classmethod
    def from_row(cls,row):
        if len(row)!=12:raise ValueError('Bentuk bukti sumber tidak sah.')
        values=list(row)
        for i in range(4):values[i]=UUID(str(values[i]))
        for i in(7,8,9,10):values[i]=cash.minor(values[i])
        return cls(*values)

@dataclass(frozen=True)
class Assignment:
    movement:cash.Movement
    category:str
    reason:str
    evidence:tuple[Proof,...]=()

@dataclass(frozen=True)
class Report:
    cash:cash.Report
    assignments:tuple[Assignment,...]
    source_access:tuple[tuple[str,bool],...]
    fingerprint:str
    def debit(self,category):return sum(a.movement.debit for a in self.assignments if a.category==category)
    def credit(self,category):return sum(a.movement.credit for a in self.assignments if a.category==category)
    def net(self,category):return self.debit(category)-self.credit(category)
    @property
    def unmapped_count(self):return sum(a.category=='unmapped'for a in self.assignments)
    @property
    def period_complete(self):return self.unmapped_count==0
    @property
    def source_coverage(self):return 'PARTIAL_IMPLEMENTATION'
    @property
    def difference(self):return self.cash.opening+sum(self.net(k)for k in CATEGORIES)-self.cash.closing

def _category(p):
    if p.family=='supplier_payment27'and p.action in('bayar','balik'):
        if p.economic_kind in('stok','penerimaan'):return 'operating'
        if p.economic_kind=='aset':return 'investing'
    if p.family=='service_receipt12'and p.economic_kind=='service_customer'and p.action in('terima','balik'):return 'operating'
    return None

def compose(report,proofs,*,source_access=()):
    """Internal trusted-reader result only. Never deserialize proofs from a request."""
    if type(report)is not cash.Report:raise ValueError('Laporan kas tidak sah.')
    grouped={r.journal:[]for r in report.rows}
    for p in proofs:
        if type(p)is not Proof or p.company!=report.company:raise PermissionError('Tenant bukti sumber tidak sesuai.')
        if p.journal not in grouped:raise ValueError('Bukti di luar snapshot kas.')
        if any(type(x)is not UUID for x in(p.company,p.journal,p.record,p.document)):raise ValueError('Identitas sumber tidak sah.')
        if any(type(x)is not int or x<0 for x in(p.debit,p.credit,p.ledger_debit,p.ledger_credit)):raise ValueError('Jumlah sumber tidak sah.')
        grouped[p.journal].append(p)
    assignments=[]
    for row in report.rows:
        evidence=tuple(sorted(grouped[row.journal],key=lambda p:(p.family,p.economic_kind,str(p.record),str(p.document),p.cash_account,p.debit,p.credit,p.action)));category='unmapped';reason='no_readable_historical_source'
        if row.pure_transfer and not evidence:category='internal';reason='all_journal_lines_canonical_cash'
        elif len(evidence)>1:reason='ambiguous_or_duplicate_provenance'
        elif evidence:
            p=evidence[0];kind=_category(p)
            if kind is None:reason='unsupported_source_semantics'
            elif row.pure_transfer:reason='source_conflicts_with_internal_cash_proof'
            elif p.cash_account not in report.cash_codes:reason='source_cash_account_outside_canonical_set'
            elif p.debit+p.credit<=0 or(p.debit,p.credit)!=(p.ledger_debit,p.ledger_credit)or(p.debit,p.credit)!=(row.debit,row.credit):reason='cash_leg_or_gross_amount_mismatch'
            elif p.action=='bayar'and(p.debit!=0 or p.credit==0)or p.action=='terima'and(p.credit!=0 or p.debit==0):reason='source_direction_mismatch'
            elif p.action=='balik'and(p.family=='supplier_payment27'and(p.credit!=0 or p.debit==0)or p.family=='service_receipt12'and(p.debit!=0 or p.credit==0)):reason='source_direction_mismatch'
            else:category=kind;reason='canonical_source_and_cash_leg_agree'
        assignments.append(Assignment(row,category,reason,evidence))
    access=tuple(sorted(source_access));raw={'ruleset':RULESET,'company':str(report.company),'ledger':report.ledger_fingerprint,'cash_set':report.cash_codes_fingerprint,'access':access,
        'rows':[(str(a.movement.journal),a.category,a.reason,a.movement.debit,a.movement.credit,[(str(p.record),str(p.document),p.family,p.economic_kind,p.cash_account,p.debit,p.credit,p.action)for p in a.evidence])for a in assignments]}
    result=Report(report,tuple(assignments),access,hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(',',':')).encode()).hexdigest())
    if result.difference or sum(result.debit(k)for k in CATEGORIES)!=report.observed_debit or sum(result.credit(k)for k in CATEGORIES)!=report.observed_credit:raise ValueError('Alokasi sumber dan mutasi kas berbeda.')
    return result

def _load(connection,report):
    access=dict(connection.execute(CAPABILITIES,(list(RELATIONS),)).fetchall())
    if set(access)!=set(RELATIONS)or any(type(v)is not bool for v in access.values()):raise ValueError('Metadata akses sumber belum sah.')
    params=dict(company=report.company,journals=[r.journal for r in report.rows]);rows=[]
    if params['journals']:
        if access[RELATIONS[0]]and access[RELATIONS[1]]:rows.extend(connection.execute(PAYMENTS,params).fetchall())
        # The view includes canonical reversal legs. Never union it with its base.
        relation=RELATIONS[2]if access[RELATIONS[2]]else RELATIONS[3]if access[RELATIONS[3]]else None
        if relation:rows.extend(connection.execute(_receipts_query(relation),params).fetchall())
    return tuple(Proof.from_row(r)for r in rows),tuple(access.items())

def read(connection,period,*,expected_company):
    if type(period)is not cash.Period or type(expected_company)is not UUID:raise ValueError('Konteks laporan tidak sah.')
    if connection.info.transaction_status!=TransactionStatus.INTRANS:raise PermissionError('Mulai satu snapshot baca sebelum klasifikasi.')
    ctx=connection.execute(cash.CONTEXT).fetchone()
    if not ctx or ctx[:2]!=('repeatable read','on')or ctx[2]!=1 or ctx[3]is None or ctx[4]!=expected_company or ctx[5:]!=(True,True):raise PermissionError('Satu principal tenant pada snapshot baca diperlukan.')
    # Reuse the installed, strict successor. No pin, weak mode or new privilege.
    if schema75.VERSION!='0075_ppn_pasangan'or not schema75.present(connection)or not financial.ready(connection):raise ValueError('Kontrak sumber75 belum terverifikasi.')
    report=cash.read(connection,period,expected_company=expected_company)
    proofs,access=_load(connection,report)
    return compose(report,proofs,source_access=access)
