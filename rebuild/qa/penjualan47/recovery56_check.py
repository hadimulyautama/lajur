"""Read-only recovery evidence for a quiescent, synthetic Sales56 fixture.

The operator supplies connections and performs backup/restore, transaction setup,
ACL application and cleanup. This module opens no connection, changes no session
setting, invokes no private function, and never commits, rolls back or writes a
file. Call capture() on the original and restored fixture inside separate
REPEATABLE READ READ ONLY transactions. Use the same UTC/date/encoding settings.

capture() requires an existing RLS-bypassing administrative reader so FORCE RLS
cannot silently turn a full-schema digest into an empty tenant digest.
capture_tenant() instead uses genuine company sessions to measure canonical
stock views. Freeze writers/auth/session creation around backup and collection:
sequence state is not MVCC, and ephemeral tables are deliberately NOT excluded.

Equality proves restoration parity, not that the original ACL/business result
was correct. Review source/ACL expectations independently before adopting pins.
Only counts/digests and non-secret catalog/role metadata leave this helper.
"""
from __future__ import annotations

import hashlib
import json

SCHEMA = "lajur"

ENVIRONMENT = """SELECT current_setting('server_version_num'),
 current_setting('transaction_isolation'),current_setting('transaction_read_only'),
 current_setting('TimeZone'),current_setting('DateStyle'),
 current_setting('server_encoding'),current_setting('client_encoding'),
 session_user,current_user,r.rolsuper OR r.rolbypassrls
 FROM pg_catalog.pg_roles r WHERE r.rolname=current_user"""

RELATIONS = """SELECT c.relname,c.relkind,pg_get_userbyid(c.relowner),
 c.relrowsecurity,c.relforcerowsecurity,c.reloptions,
 CASE WHEN c.relkind IN('v','m')THEN pg_get_viewdef(c.oid,true)END,
 (SELECT jsonb_agg(jsonb_build_array(
 CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee)END,
 pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)
 ORDER BY a.grantee::regrole::text,a.privilege_type)
 FROM aclexplode(coalesce(c.relacl,acldefault(
 CASE WHEN c.relkind='S'THEN 's'::"char" ELSE 'r'::"char" END,c.relowner)))a)
 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur' ORDER BY c.relname"""

COLUMNS = """SELECT c.relname,a.attnum,a.attname,
 format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attisdropped,
 a.attidentity,a.attgenerated,pg_get_expr(d.adbin,d.adrelid),
 CASE WHEN a.attcollation=0 THEN NULL ELSE
 (SELECT ns.nspname||'.'||co.collname FROM pg_collation co JOIN pg_namespace ns
 ON ns.oid=co.collnamespace WHERE co.oid=a.attcollation)END,
 (SELECT jsonb_agg(jsonb_build_array(
 CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x.grantee)END,
 pg_get_userbyid(x.grantor),x.privilege_type,x.is_grantable)
 ORDER BY x.grantee::regrole::text,x.privilege_type)FROM aclexplode(a.attacl)x)
 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
 JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0
 LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)
 WHERE n.nspname='lajur' ORDER BY c.relname,a.attnum"""

FUNCTIONS = """SELECT p.proname,oidvectortypes(p.proargtypes),
 pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,
 pg_get_functiondef(p.oid),
 (SELECT jsonb_agg(jsonb_build_array(
 CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee)END,
 pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)
 ORDER BY a.grantee::regrole::text,a.privilege_type)
 FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a)
 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='lajur' AND p.prokind IN('f','p')
 ORDER BY p.proname,oidvectortypes(p.proargtypes)"""

CONSTRAINTS = """SELECT r.relname,c.conname,c.contype,c.condeferrable,
 c.condeferred,c.convalidated,c.conenforced,pg_get_constraintdef(c.oid,true)
 FROM pg_constraint c JOIN pg_class r ON r.oid=c.conrelid
 JOIN pg_namespace n ON n.oid=r.relnamespace WHERE n.nspname='lajur'
 ORDER BY r.relname,c.conname"""

TRIGGERS = """SELECT r.relname,CASE WHEN t.tgisinternal THEN NULL ELSE t.tgname END,
 ns.nspname||'.'||p.proname||'('||oidvectortypes(p.proargtypes)||')',
 t.tgtype,t.tgenabled,t.tgisinternal,t.tgdeferrable,t.tginitdeferred,
 t.tgattr::text,encode(t.tgargs,'hex'),c.conname,
 CASE WHEN t.tgisinternal THEN NULL ELSE pg_get_triggerdef(t.oid,true)END
 FROM pg_trigger t JOIN pg_class r ON r.oid=t.tgrelid
 JOIN pg_namespace n ON n.oid=r.relnamespace
 JOIN pg_proc p ON p.oid=t.tgfoid JOIN pg_namespace ns ON ns.oid=p.pronamespace
 LEFT JOIN pg_constraint c ON c.oid=t.tgconstraint WHERE n.nspname='lajur'
 ORDER BY r.relname,c.conname,t.tgtype,t.tgenabled,
 CASE WHEN t.tgisinternal THEN NULL ELSE t.tgname END"""

POLICIES = """SELECT r.relname,p.polname,p.polcmd,p.polpermissive,
 (SELECT jsonb_agg(CASE WHEN v=0 THEN 'PUBLIC'ELSE pg_get_userbyid(v)END
 ORDER BY CASE WHEN v=0 THEN 'PUBLIC'ELSE pg_get_userbyid(v)END)
 FROM unnest(p.polroles)v),pg_get_expr(p.polqual,p.polrelid),
 pg_get_expr(p.polwithcheck,p.polrelid)
 FROM pg_policy p JOIN pg_class r ON r.oid=p.polrelid
 JOIN pg_namespace n ON n.oid=r.relnamespace WHERE n.nspname='lajur'
 ORDER BY r.relname,p.polname"""

INDEXES = """SELECT r.relname,i.indisunique,i.indisprimary,i.indisvalid,
 i.indisready,pg_get_indexdef(i.indexrelid)
 FROM pg_index i JOIN pg_class r ON r.oid=i.indrelid
 JOIN pg_namespace n ON n.oid=r.relnamespace WHERE n.nspname='lajur'
 ORDER BY r.relname,pg_get_indexdef(i.indexrelid)"""

ROLES = """SELECT rolname,rolsuper,rolinherit,rolcreaterole,rolcreatedb,
 rolcanlogin,rolreplication,rolbypassrls,rolconnlimit,rolvaliduntil::text,rolconfig
 FROM pg_roles WHERE starts_with(rolname,'lajur_') ORDER BY rolname"""

MEMBERSHIPS = """SELECT parent.rolname,member.rolname,grantor.rolname,
 m.admin_option,m.inherit_option,m.set_option
 FROM pg_auth_members m JOIN pg_roles parent ON parent.oid=m.roleid
 JOIN pg_roles member ON member.oid=m.member
 JOIN pg_roles grantor ON grantor.oid=m.grantor
 WHERE starts_with(parent.rolname,'lajur_')OR starts_with(member.rolname,'lajur_')
 ORDER BY parent.rolname,member.rolname,grantor.rolname"""

SEQUENCES = """SELECT schemaname,sequencename,sequenceowner,data_type::text,
 start_value,min_value,max_value,increment_by,cycle,cache_size,last_value
 FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename"""

LEDGER = """SELECT j.perusahaan_id::text,j.tanggal::text,b.akun,
 count(*)::text,sum(b.debit)::text,sum(b.kredit)::text
 FROM lajur.jurnal j JOIN lajur.baris_jurnal b
 ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
 GROUP BY j.perusahaan_id,j.tanggal,b.akun ORDER BY 1,2,3"""

JOURNAL_BALANCE = """SELECT j.perusahaan_id::text,j.id::text,
 count(b.urutan)::text,coalesce(sum(b.debit),0)::text,
 coalesce(sum(b.kredit),0)::text
 FROM lajur.jurnal j LEFT JOIN lajur.baris_jurnal b
 ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
 GROUP BY j.perusahaan_id,j.id ORDER BY 1,2"""

COST_POOLS = """WITH used AS(
 SELECT perusahaan_id,sumber_id,sum(jumlah)jumlah,sum(nilai)nilai
 FROM lajur.alokasi_biaya_stok GROUP BY perusahaan_id,sumber_id)
 SELECT s.perusahaan_id::text,s.gudang_id::text,s.produk_id::text,
 sum(s.jumlah-coalesce(u.jumlah,0))::text,
 sum(s.nilai-coalesce(u.nilai,0))::text
 FROM lajur.sumber_biaya_stok s LEFT JOIN used u
 ON(u.perusahaan_id,u.sumber_id)=(s.perusahaan_id,s.id)
 GROUP BY s.perusahaan_id,s.gudang_id,s.produk_id ORDER BY 1,2,3"""

TENANT_STOCK = """SELECT perusahaan_id::text,gudang_id::text,produk_id::text,
 sum(perubahan_jumlah)::text,sum(perubahan_nilai)::text
 FROM lajur.peristiwa_stok GROUP BY perusahaan_id,gudang_id,produk_id
 ORDER BY 1,2,3"""


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str)


def _digest_rows(rows):
    digest = hashlib.sha256()
    count = 0
    for row in rows:
        encoded = _json(row).encode("utf8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
        count += 1
    return {"rows": count, "sha256": digest.hexdigest()}


def _rows(conn, query):
    cursor = conn.execute(query)
    while True:
        batch = cursor.fetchmany(512)
        if not batch:
            return
        yield from batch


def _environment(conn, *, full_schema):
    row = conn.execute(ENVIRONMENT).fetchone()
    if not row or row[1:3] != ("repeatable read", "on"):
        raise ValueError("Supply an existing REPEATABLE READ READ ONLY transaction.")
    if row[3] != "UTC" or not row[4].startswith("ISO") or row[5:7] != ("UTF8", "UTF8"):
        raise ValueError("Capture requires UTC, ISO dates and UTF8 on both fixtures.")
    if full_schema and not row[9]:
        raise ValueError("Full schema capture requires the existing administrative RLS-bypassing reader.")
    return {"postgres": row[0], "timezone": row[3], "dates": row[4],
            "encoding": row[5:7]}


def _quote_identifier(value):
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("Invalid catalog identifier.")
    return '"' + value.replace('"', '""') + '"'


def capture(conn, contract, *, expected_table_count=137):
    """Capture every lajur table, identities, structure and canonical aggregates.

    contract is the exact reviewed app.penjualan47_startup module supplied by the
    operator. No readiness flag/pin is changed or inferred by this function.
    """
    environment = _environment(conn, full_schema=True)
    names = [r[0] for r in _rows(conn, """SELECT c.relname FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'
        AND c.relkind IN('r','p') ORDER BY c.relname""")]
    if len(names) != expected_table_count:
        raise ValueError("Unexpected table inventory: " + str(len(names)))
    tables = {}
    for name in names:
        query = ('SELECT row_json FROM (SELECT to_jsonb(t)::text AS row_json FROM '
                 + _quote_identifier(SCHEMA) + '.' + _quote_identifier(name)
                 + ' t) q ORDER BY row_json COLLATE "C"')
        tables[name] = _digest_rows(_rows(conn, query))
    relation_rows = list(_rows(conn, RELATIONS))
    function_rows = list(_rows(conn, FUNCTIONS))
    structural = {label: _digest_rows(_rows(conn, query)) for label, query in (
        ("columns", COLUMNS), ("constraints", CONSTRAINTS),
        ("triggers", TRIGGERS), ("policies", POLICIES), ("indexes", INDEXES))}
    structural["relations"] = _digest_rows(relation_rows)
    structural["functions"] = _digest_rows(function_rows)
    security = {
        "relations": [list(r[:6]) + [r[7]] for r in relation_rows],
        "functions": [list(r[:5]) + [r[6]] for r in function_rows]}
    global_roles = {
        "roles": list(_rows(conn, ROLES)),
        "memberships": list(_rows(conn, MEMBERSHIPS))}
    registry = list(_rows(conn, """SELECT versi,sha256 FROM lajur.migrasi_modul
        WHERE left(versi,4) BETWEEN '0047' AND '0056' ORDER BY versi"""))
    if registry != sorted(contract.MIGRATION_PINS.items()):
        raise ValueError("Stored migration hashes differ from the reviewed source.")
    ledger = list(_rows(conn, LEDGER))
    journal_balances = list(_rows(conn, JOURNAL_BALANCE))
    if any(r[3] != r[4] or int(r[2]) < 2 for r in journal_balances):
        raise ValueError("Canonical journal is unbalanced or has insufficient legs.")
    return {
        "format": "sales56-recovery-v1", "environment": environment,
        "tables": tables, "structure": structural, "security": security,
        "package_catalogue": conn.execute(contract.CATALOG).fetchone()[0],
        "registry": registry, "global_roles": global_roles,
        "sequences": list(_rows(conn, SEQUENCES)),
        "ledger": ledger, "journal_balances": journal_balances,
        "cost_pools": list(_rows(conn, COST_POOLS)),
    }


def capture_tenant(conn, *, expected_company):
    """Canonical stock using A/B and an independently known fixture company."""
    environment = _environment(conn, full_schema=False)
    identity = conn.execute("SELECT session_user,current_user").fetchone()
    if (not identity or identity[0] != identity[1]
            or identity[0] not in ("lajur_pilot_a", "lajur_pilot_b")):
        raise ValueError("Use the genuine A/B company login without switching.")
    context = list(_rows(conn, """SELECT pengguna_id::text,perusahaan_id::text
        FROM lajur.konteks()"""))
    if len(context) != 1 or context[0][1] != str(expected_company):
        raise ValueError("Company context differs from the independent fixture mapping.")
    return {"format": "sales56-tenant-recovery-v1", "environment": environment,
            "principal": identity[0], "context": context[0],
            "ledger": list(_rows(conn, LEDGER)),
            "stock": list(_rows(conn, TENANT_STOCK))}


def compare(source, restored):
    """Return differing section names; equality is not source/ACL authorization."""
    return {"equal": _json(source) == _json(restored),
            "different": sorted(k for k in set(source) | set(restored)
                                if _json(source.get(k)) != _json(restored.get(k)))}


def assert_equal(source, restored):
    result = compare(source, restored)
    if not result["equal"]:
        raise ValueError("Recovery mismatch: " + ", ".join(result["different"]))
    return result
