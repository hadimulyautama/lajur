"""Legacy catalogue checks: disabled human logins are valid only with pinned System41.

Run the old strict query first. A disabled human login never skips any owner,
RLS, grant or role-capability predicate; after verifying the installed contract
on this same connection, only the LOGIN atom may differ on the second read.
"""
from . import otomasi_perusahaan_startup41 as contract

TOKEN = "__LOGIN_REQUIREMENT__"
STRICT = "r.rolcanlogin"
COMPANY = "(CASE WHEN r.rolcanlogin THEN true WHEN r.rolname IN ('lajur_pilot_a','lajur_pilot_b') THEN true ELSE false END)"
REGISTRY_EXISTS = "SELECT to_regprocedure('lajur.registri_otomasi_perusahaan41()') IS NOT NULL"
REGISTRY = "SELECT lajur.registri_otomasi_perusahaan41()"


def catalog_row(connection, query, params=()):
    if query.count(TOKEN) != 1:
        raise ValueError("One explicit login predicate is required.")
    row = connection.execute(query.replace(TOKEN, STRICT), params).fetchone()
    if row != (True, True, False):
        return row
    # Registry must exist and its interface/ACL/catalogue must match before it
    # is invoked. No direct access to the private migration table, no GUC,
    # global cache, employee-active lookup or static call on schema40.
    if connection.execute(REGISTRY_EXISTS).fetchone() != (True,):
        return row
    from . import rekonsiliasi_bank_gate as successor
    expected=contract.EXPECTED
    if successor.installed(connection):
        try:expected=successor.system_catalogue(connection)
        except ValueError:return row
    else:
        from . import pembelian_ppn60_startup as reader60
        if reader60.installed(connection):
            if not reader60.ready(connection):return row
            expected=reader60.SYSTEM_AFTER
    if connection.execute(contract.CATALOG).fetchone() != (expected,):
        return row
    if connection.execute(REGISTRY).fetchone() != (contract.MIGRATION_SHA,):
        return row
    return connection.execute(query.replace(TOKEN, COMPANY), params).fetchone()
