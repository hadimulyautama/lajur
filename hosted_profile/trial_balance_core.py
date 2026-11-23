"""Neraca Saldo calculation for a future verified, tenant-bound reader.

This helper is not a route or an authorization boundary. Callers MUST obtain
an independently verified read-only PostgreSQL principal bound to the company,
with RLS on all three canonical tables. No request value may supply authority.
"""
from lajur.accounting import ValidationError, iso_date

# Source parity: lajur.accounting.trial_balance; explicit company joins prevent
# same-ID collisions between companies, in addition to mandatory database RLS.
QUERY = '''WITH movements AS (
 SELECT l.company_id,l.account_id,l.debit_minor,l.credit_minor,e.effective_date
 FROM ledger.journal_lines l JOIN ledger.journal_entries e
   ON e.company_id=l.company_id AND e.id=l.entry_id
 WHERE l.company_id=%s AND e.state='posted' AND e.effective_date<=%s
) SELECT a.id,a.code,a.name,a.kind,
 COALESCE(SUM(CASE WHEN m.effective_date<%s THEN m.debit_minor-m.credit_minor ELSE 0 END),0),
 COALESCE(SUM(CASE WHEN m.effective_date>=%s THEN m.debit_minor ELSE 0 END),0),
 COALESCE(SUM(CASE WHEN m.effective_date>=%s THEN m.credit_minor ELSE 0 END),0)
 FROM ledger.accounts a LEFT JOIN movements m
 ON m.company_id=a.company_id AND m.account_id=a.id
 WHERE a.company_id=%s
 GROUP BY a.company_id,a.id,a.code,a.name,a.kind ORDER BY a.code'''


def _trial_balance_for_verified_reader(connection, company, start, end):
    """Internal calculation only; no HTTP caller or unchecked connection."""
    start, end=iso_date(start),iso_date(end)
    if start>end:
        raise ValidationError('Awal periode harus sebelum akhir periode.')
    rows=connection.execute(QUERY,(company,end,start,start,start,company)).fetchall()
    result=[]
    for identity,code,name,kind,opening,debit,credit in rows:
        result.append({'id':identity,'code':code,'name':name,'kind':kind,
                       'opening':opening,'debit':debit,'credit':credit,
                       'closing':opening+debit-credit})
    return result
