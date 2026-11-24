"""Isolated shared-ledger adapter candidate; deliberately not wired to Django.

Requires a trusted server-side tenant/role resolver, a dedicated connection
factory, and a separately verified schema/RLS installer. No secrets or DSNs
are accepted here. Never use for deployment until all three are implemented.
"""
from pathlib import Path
import os
import re
import sqlite3
from uuid import UUID, uuid4

import sqlglot
from sqlglot import exp
from psycopg.pq import TransactionStatus
from lajur.shared_pg_compat import CompanyConnection, Result, Row
from hosted_volume_evidence import storage_ready as attachment_storage_ready

_REQUIRED_GUARD_TABLES=frozenset({"budget_versions","budget_observations","goods_contracts",
    "goods_stage_executions","goods_execution_voids","goods_amendments",
    "goods_agreement_events","goods_advances","goods_stage_invoices"})

class SharedLedgerDenied(Exception):
    pass


class CommitOutcomeUnknown(Exception):
    """The COMMIT command failed; do not replay without reconciliation."""


def _manual_descriptions(data):
    """Typed descriptions; keep the original request unchanged for replay."""
    from . import accounting as ac
    raw = data.get('description', '')
    if type(raw) is not str:
        raise ValueError('manual description unavailable')
    description = ac.text(raw, 'Keterangan', 500)
    lines = [ac.text(item.get('description', 'Jurnal umum'), 'Deskripsi', 300)
             for item in data['lines']]
    return description, lines


class SharedLedgerConnection(CompanyConnection):
    """Reuse the existing domain SQL translator, but never its bootstrap close."""

    def __init__(self, raw, company_id, role, storage_root, specs):
        super().__init__(raw, company_id, storage_root, specs)
        self._expected_role = role
        self._owned_savepoints = []

    def _verify_binding(self):
        role, current, tenant, search_path = self._connection.execute(
            "SELECT session_user, current_user, lajur_private.current_company()::text, current_setting('search_path')"
        ).fetchone()
        if (role != self._expected_role or current != role or tenant != self.company_id
                or search_path != 'pg_catalog, lajur_ledger, pg_temp'):
            raise SharedLedgerDenied("Ledger binding unavailable")

    def _deny_savepoint(self):
        try:self.rollback()
        finally:self.close()
        raise SharedLedgerDenied("Savepoint unavailable")

    def attachment_root(self):
        """Resolve an existing tenant root from server-owned ledger context."""
        self._verify_binding()
        try:
            if attachment_storage_ready(os.environ) is not True:raise ValueError
            company=str(UUID(self.company_id))
            if company!=self.company_id or not isinstance(self.storage_root,Path) or not self.storage_root.is_absolute():
                raise ValueError
            target=self.storage_root/'companies'/company/'attachments'
            if not hasattr(os,'O_NOFOLLOW') or not hasattr(os,'O_DIRECTORY'):raise ValueError
            handles=[]
            try:
                fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);handles.append(fd)
                for component in target.parts[1:]:
                    if component in ('','.','..'):raise ValueError
                    fd=os.open(component,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);handles.append(fd)
            finally:
                for handle in reversed(handles):os.close(handle)
            return target
        except (OSError,ValueError,TypeError,AttributeError):
            raise SharedLedgerDenied('Attachment storage unavailable') from None

    def _metadata(self, statement):
        # Legacy metadata helpers reference `ledger`/local runtime config.
        # The real shared-schema replacements remain work to be done.
        text = statement.lstrip()
        if re.match(r"(?i)(PRAGMA|CREATE|ALTER|DROP|GRANT|REVOKE)\b", text):
            raise sqlite3.NotSupportedError("Shared ledger metadata operation unavailable")
        return None

    def approval_dependency_snapshot(self):
        """Read dependency state without committing or writing ledger data.

        A root read uses a repeatable-read, read-only transaction, and always
        rolls it back. Inside an existing transaction use a savepoint and leave
        ownership of that transaction to its caller.
        """
        from .approvals import dependencies
        nested=self.in_transaction
        savepoint='approval_read_'+uuid4().hex
        if nested:
            self._connection.execute('SAVEPOINT '+savepoint)
            try:
                value=dependencies(self)
            except BaseException:
                try:
                    self._connection.execute('ROLLBACK TO SAVEPOINT '+savepoint)
                    self._connection.execute('RELEASE SAVEPOINT '+savepoint)
                except Exception:self.close()
                raise
            try:self._connection.execute('RELEASE SAVEPOINT '+savepoint)
            except Exception:
                self.close()
                raise
            return value
        self._connection.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
        try:
            return dependencies(self)
        finally:
            try:self._connection.execute('ROLLBACK')
            except Exception:
                self.close()
                raise

    def _required_table_probe(self, text, parameters):
        """Support only known guard queries; missing/unsafe tables fail closed."""
        normalized=" ".join(text.lower().split())
        if normalized == "select name from sqlite_master where type='table' order by name" and not parameters:
            if not self.in_transaction:
                raise SharedLedgerDenied("Approval inventory requires transaction")
            from .approval_inventory import load_manifest, validate_inventory
            self.lock_company_writer()
            validate_inventory(self._connection,self._expected_role,self.company_id)
            return Result([Row(["name"],[name]) for name in load_manifest()["tables"]])
        literals={
            "select name from sqlite_master where type='table' and name='budget_versions'":("budget_versions","name"),
            "select 1 from sqlite_master where type='table' and name='budget_observations'":("budget_observations","1"),
            "select 1 from sqlite_master where type='table' and name='goods_amendments'":("goods_amendments","1"),
        }
        if normalized in literals and not parameters:
            name,column=literals[normalized]
        elif normalized=="select 1 from sqlite_master where type='table' and name=?" and len(parameters)==1 and parameters[0] in _REQUIRED_GUARD_TABLES:
            name,column=parameters[0],"1"
        else:
            raise SharedLedgerDenied("Unsupported ledger introspection")
        row=self._connection.execute("""SELECT c.relkind,c.relrowsecurity,c.relforcerowsecurity,
            pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),
            pg_catalog.has_table_privilege(current_user,c.oid,'SELECT'),
            EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attname='company_id' AND a.attnum>0 AND NOT a.attisdropped AND a.attnotnull AND a.atttypid='pg_catalog.uuid'::regtype),
            EXISTS(SELECT 1 FROM pg_catalog.aclexplode(COALESCE(c.relacl,pg_catalog.acldefault('r',c.relowner))) a WHERE a.grantee=0)
          FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='lajur_ledger' AND c.relname=%s AND c.relkind IN ('r','p')""",(name,)).fetchone()
        if row is None or tuple(row) not in (("r",True,True,False,True,True,False),("p",True,True,False,True,True,False)):
            raise SharedLedgerDenied("Required ledger guard table unavailable")
        return Result([Row([column],[name if column=="name" else 1])])

    def execute(self, statement, parameters=()):
        text = statement.strip().rstrip(";")
        if ";" in text or not re.match(r"(?i)^(WITH|SELECT|INSERT|UPDATE|DELETE|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE)\b", text):
            raise sqlite3.NotSupportedError("Shared ledger statement unavailable")
        if re.match(r"(?i)^WITH\b", text):
            try:
                parsed = sqlglot.parse(text, read="sqlite")
                if len(parsed)!=1 or not isinstance(parsed[0],(exp.Select,exp.Union)) or any(isinstance(node,(exp.Insert,exp.Update,exp.Delete,exp.Create,exp.Drop,exp.Alter)) for node in parsed[0].walk()):
                    raise sqlite3.NotSupportedError("Shared ledger CTE must be read-only")
            except sqlite3.NotSupportedError:
                raise
            except Exception as exc:
                raise sqlite3.NotSupportedError("Shared ledger CTE unavailable") from exc
        if re.match(r"(?i)^BEGIN\b", text) and not re.fullmatch(r"(?i)BEGIN(?:\s+IMMEDIATE)?", text):
            raise sqlite3.NotSupportedError("Shared ledger transaction mode unavailable")
        if re.search(r"(?i)\bsqlite_master\b",text):
            self._verify_binding()
            return self._required_table_probe(text,parameters)
        if text.upper() == "COMMIT":
            self.commit()
            return Result([])
        if text.upper() == "ROLLBACK":
            self.rollback()
            return Result([])
        # Only the transaction helper's unquoted UUID names are admitted. A
        # failed PG transaction cannot run the usual binding SELECT until its
        # own savepoint has been rolled back; no other query gets this bypass.
        match = re.fullmatch(r"(?i)(SAVEPOINT|ROLLBACK\s+TO\s+SAVEPOINT|RELEASE\s+SAVEPOINT)\s+(s_[a-f0-9]{32})", text)
        if match:
            command, name = " ".join(match.group(1).upper().split()), match.group(2)
            status = self._connection.info.transaction_status
            if self._connection.info.backend_pid != self._backend_pid:
                self.close()
                raise SharedLedgerDenied("Savepoint connection unavailable")
            if command == "SAVEPOINT":
                if status != TransactionStatus.INTRANS or any(item[0] == name for item in self._owned_savepoints):
                    self._deny_savepoint()
                self._verify_binding()
                txid = self._connection.execute("SELECT pg_catalog.txid_current()").fetchone()[0]
                self._connection.execute("SAVEPOINT " + name)
                self._owned_savepoints.append((name, self._backend_pid, txid))
                return Result([])
            if not self._owned_savepoints or self._owned_savepoints[-1][:2] != (name, self._backend_pid):
                self._deny_savepoint()
            if status not in (TransactionStatus.INTRANS, TransactionStatus.INERROR):
                self._deny_savepoint()
            if command == "RELEASE SAVEPOINT" and status != TransactionStatus.INTRANS:
                self._deny_savepoint()
            try:
                if status == TransactionStatus.INTRANS:
                    self._verify_binding()
                if command == "ROLLBACK TO SAVEPOINT":
                    self._connection.execute("ROLLBACK TO SAVEPOINT " + name)
                self._verify_binding()
                txid = self._connection.execute("SELECT pg_catalog.txid_current()").fetchone()[0]
                if txid != self._owned_savepoints[-1][2]:
                    raise SharedLedgerDenied("Savepoint transaction unavailable")
                if command == "RELEASE SAVEPOINT":
                    self._connection.execute("RELEASE SAVEPOINT " + name)
                    self._owned_savepoints.pop()
                return Result([])
            except Exception as exc:
                try:self.rollback()
                finally:self.close()
                raise SharedLedgerDenied("Savepoint recovery unavailable") from exc
        if re.match(r"(?i)^(SAVEPOINT|RELEASE\s+SAVEPOINT|ROLLBACK\s+TO)\b", text):
            self._deny_savepoint()
        if re.match(r"(?i)^(INSERT|UPDATE|DELETE)\b", text) and not self.in_transaction:
            raise SharedLedgerDenied("Explicit transaction required")
        self._verify_binding()
        return super().execute(statement, parameters)

    def commit(self):
        if not self.in_transaction:
            return
        if self._owned_savepoints:
            self.rollback()
            raise SharedLedgerDenied("Savepoint transaction unavailable")
        try:
            self._connection.execute("SET LOCAL lock_timeout = '5s'")
            role, current, tenant, search_path = self._connection.execute(
                "SELECT session_user, current_user, lajur_private.lock_current_binding()::text, current_setting('search_path')"
            ).fetchone()
            if (role, current, tenant, search_path) != (self._expected_role, self._expected_role, self.company_id, 'pg_catalog, lajur_ledger, pg_temp'):
                raise SharedLedgerDenied("Ledger binding unavailable")
        except Exception as exc:
            try:
                self._connection.execute("ROLLBACK")
            except Exception:
                self.close()
            raise SharedLedgerDenied("Ledger binding unavailable before commit") from exc
        try:
            # Explicit SQL is used because this candidate uses autocommit
            # connections with explicit BEGIN. The binding row lock is held
            # by PostgreSQL until this command completes.
            self._connection.execute("COMMIT")
        except Exception as exc:
            self.close()
            raise CommitOutcomeUnknown("Commit outcome requires reconciliation") from exc

    def rollback(self):
        try:
            if self.in_transaction:
                self._connection.execute("ROLLBACK")
        except Exception:
            self.close()
            raise
        finally:
            self._owned_savepoints.clear()

    def executescript(self, source):
        raise sqlite3.NotSupportedError("Shared ledger migration unavailable")

    def close(self):
        if not self._closed:
            try:
                self._connection.close()
            finally:
                self._closed = True


class AuthorityFencedConnection(SharedLedgerConnection):
    """Require the composed authority before the existing commit guard."""
    def __init__(self,raw,company_id,role,storage_root,specs,fence):
        from .authority_fence import AuthorityFence
        if not isinstance(fence,AuthorityFence):raise ValueError('Authority fence unavailable')
        super().__init__(raw,company_id,role,storage_root,specs)
        self._authority_fence=fence

    def _verify_binding(self):
        # Existing binding check remains unchanged for non-standalone fences.
        super()._verify_binding()
        from django_runtime.standalone_manual_fence_review import StandaloneManualFence
        if type(self._authority_fence) is not StandaloneManualFence:
            return
        from hosted_request_binding import require_binding
        try:
            binding=require_binding(self.company_id)
            actor=binding.user_id
            if not isinstance(actor,str) or str(UUID(actor))!=actor:
                raise ValueError('actor unavailable')
            row=self._connection.execute('SELECT lajur_private.current_actor()::text').fetchone()
            if tuple(row or ())!=(actor,):raise ValueError('actor mismatch')
        except Exception:
            raise SharedLedgerDenied('Ledger binding unavailable') from None

    def _standalone_locked(self):
        from django_runtime.standalone_manual_fence_review import StandaloneManualFence
        return type(self._authority_fence) is StandaloneManualFence

    def _start_standalone_transaction(self):
        from hosted_request_binding import require_binding
        from standalone_lock_protocol import acquire_manual
        try:
            self._verify_binding()
            binding=require_binding(self.company_id)
            self._connection.execute('BEGIN')
            acquire_manual(self._connection,binding,self._expected_role)
            self._verify_binding()
        except Exception:
            try:self.rollback()
            except Exception:self.close()
            raise SharedLedgerDenied('Authority lock unavailable') from None

    def execute(self, statement, parameters=()):
        # Keep legacy fences exactly on their existing path. For standalone,
        # acquire the global, tenant and Company locks before business work.
        if not self._standalone_locked():
            return super().execute(statement,parameters)
        if not isinstance(statement,str):
            raise SharedLedgerDenied('Ledger statement unavailable')
        text=statement.strip()
        if not self.in_transaction and re.fullmatch(r'(?i)BEGIN(?:\s+IMMEDIATE)?',text):
            self._start_standalone_transaction()
            return Result([])
        if not self.in_transaction and re.match(r'(?i)^(SELECT|WITH)\b',text):
            self._start_standalone_transaction()
            try:
                result=super().execute(statement,parameters)
                # Keep the authority lock until the complete result has been
                # fetched. Bound memory for this manual-only pilot candidate.
                rows=[]
                while True:
                    row=result.fetchone()
                    if row is None:break
                    if len(rows)>=5000:raise SharedLedgerDenied('Read result unavailable')
                    rows.append(row)
                self.rollback()
                return Result(rows)
            except Exception:
                try:self.rollback()
                except Exception:self.close()
                raise
        return super().execute(statement,parameters)

    @property
    def uses_standalone_manual_writer(self):
        return self._standalone_locked()

    def post_manual_standalone(self, actor, data, key):
        """Call only the fixed DB writer on this active bound transaction.

        No request chooses a function, tenant, role or connection. The
        surrounding domain transaction retains its budget/goods/approval guards
        and commit fence. This isolated seam remains unavailable until its DB
        owner, grants, schema and helper parity have passed acceptance.
        """
        from hosted_request_binding import require_binding
        from psycopg import sql
        from psycopg.types.json import Jsonb
        from . import accounting as ac
        try:
            if not self._standalone_locked() or not self.in_transaction or len(self._owned_savepoints)>1:
                raise ValueError
            # The standalone bridge owns an outer transaction; create_manual
            # enters one managed savepoint. Reject foreign/stale nesting.
            if self._owned_savepoints:
                name,pid,txid=self._owned_savepoints[0]
                if (not re.fullmatch(r's_[a-f0-9]{32}',name) or pid!=self._backend_pid
                    or type(txid) is not int or txid<=0
                    or self._connection.execute('SELECT pg_catalog.txid_current()').fetchone()!=(txid,)):raise ValueError
            binding=require_binding(self.company_id)
            if str(actor['id'])!=binding.user_id or type(data) is not dict or type(key) is not str:
                raise ValueError
            self._verify_binding()
            raw=data.get('lines')
            if not isinstance(raw,list) or not 2<=len(raw)<=50 or any(not isinstance(x,dict) for x in raw):
                raise ValueError
            raw_date=data.get('date'); raw_description=data.get('description','')
            if type(raw_date) is not str or type(raw_description) is not str:
                raise ValueError
            ac.iso_date(raw_date)
            description, descriptions = _manual_descriptions(data)
            values=[]
            for item, line_description in zip(raw, descriptions, strict=True):
                account_id=str(item.get('account_id',''))
                debit=ac.money(item.get('debit','0'),positive=False)
                credit=ac.money(item.get('credit','0'),positive=False)
                values.extend((account_id,debit,credit,line_description))
            row=sql.SQL('ROW(%s,%s,%s,%s)::lajur_ledger.manual_writer_line')
            query=sql.SQL('SELECT lajur_ledger.post_manual_candidate(%s::date,%s,%s,ARRAY[{}],%s::jsonb)').format(sql.SQL(',').join([row]*len(raw)))
            before=self._backend_pid
            result=self._connection.execute(query,(raw_date,description,key,*values,Jsonb(data))).fetchone()
            if (not self.in_transaction or self._connection.info.backend_pid!=before
                or not result or len(result)!=1 or not isinstance(result[0],str)
                or str(UUID(result[0]))!=result[0]):raise ValueError
            self._verify_binding()
            return result[0]
        except ac.ValidationError:
            raise
        except Exception:
            raise SharedLedgerDenied('Manual writer unavailable') from None

    def commit(self):
        if not self.in_transaction:return
        if self._owned_savepoints:
            self.rollback()
            raise SharedLedgerDenied('Savepoint transaction unavailable')
        try:
            from hosted_request_binding import require_binding
            from .authority_fence import FenceReceipt
            binding=require_binding(self.company_id)
            if binding.company_id!=self.company_id:raise SharedLedgerDenied('Authority fence unavailable')
            self._verify_binding()
            receipt=self._authority_fence.acquire(self._connection,binding,self._expected_role,self._backend_pid)
            if (type(receipt) is not FenceReceipt or receipt.allowed is not True
                or receipt.actor_id!=binding.user_id or receipt.company_id!=self.company_id
                or receipt.role!=self._expected_role or receipt.backend_pid!=self._backend_pid
                or not self.in_transaction):raise SharedLedgerDenied('Authority fence unavailable')
            self._verify_binding()
        except Exception as exc:
            try:self.rollback()
            except Exception:self.close()
            raise SharedLedgerDenied('Authority fence unavailable') from exc
        # Parent retains its existing binding lock and unknown-COMMIT contract.
        return super().commit()


def open_shared_ledger(company_id, expected_role, open_dedicated_connection, storage_root: Path, specs, *, fence):
    """Open only after identity, role, schema, and RLS structure checks.

    The caller MUST supply an authenticated tenant and trusted role mapping;
    this function does not itself authenticate the user or validate policies.
    It never reuses or returns a connection to a shared pool.
    """
    try:
        tenant = str(UUID(company_id))
        if tenant != company_id or not isinstance(expected_role, str) or not expected_role:
            raise ValueError("invalid identity")
    except (ValueError, TypeError, AttributeError) as exc:
        raise SharedLedgerDenied("Ledger binding unavailable") from exc
    from .authority_fence import AuthorityFence
    if not isinstance(fence,AuthorityFence):raise SharedLedgerDenied('Authority fence unavailable')
    raw = open_dedicated_connection()
    try:
        if raw.autocommit is not True or raw.info.transaction_status != TransactionStatus.IDLE:
            raise SharedLedgerDenied("Dedicated idle connection required")
        info = raw.execute("""SELECT session_user,current_user,lajur_private.current_company()::text,
            r.rolsuper,r.rolbypassrls,r.rolcreatedb,r.rolcreaterole,
            EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members WHERE member=r.oid),
            pg_catalog.has_schema_privilege(current_user,'lajur_ledger','CREATE'),
            current_setting('default_transaction_isolation')
          FROM pg_catalog.pg_roles r WHERE r.rolname=current_user""").fetchone()
        if info != (expected_role, expected_role, tenant, False, False, False, False, False, False, 'read committed'):
            raise SharedLedgerDenied("Ledger binding unavailable")
        tables = raw.execute("""SELECT c.relrowsecurity,c.relforcerowsecurity,
            pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER')
          FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='lajur_ledger' AND c.relkind IN ('r','p')""").fetchall()
        if not tables or any(row != (True, True, False) for row in tables):
            raise SharedLedgerDenied("Ledger scope unavailable")
        raw.execute("SET search_path=pg_catalog,lajur_ledger,pg_temp")
        if raw.execute("SELECT current_setting('search_path')").fetchone() != ('pg_catalog, lajur_ledger, pg_temp',):
            raise SharedLedgerDenied("Ledger search path unavailable")
        return AuthorityFencedConnection(raw, tenant, expected_role, storage_root, specs, fence)
    except BaseException:
        raw.close()
        raise
