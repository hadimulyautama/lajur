"""Unwired DP GET renderer for a separately trusted PG connection/profile.

This is not a route, credential source, production authority, or ready signal.
Only a server composition may provide the connection and profile evidence.
"""
from dataclasses import dataclass
import json
import re
from uuid import UUID
from django.middleware.csrf import get_token
from lajur import document_snapshots,progress_billing_ui
from lajur.security import AccessDenied
from lajur.shared_ledger_scoped import AuthorityFencedConnection
from lajur.ui_permissions import write_scope
from .dp_get_readonly_review import authorize_dp_form_get

@dataclass(frozen=True)
class TrustedProfileEvidence:
    company_id: str
    revision: int
    sha256: str


def render_dp_get(request, connection, profile_evidence):
    """Render one permitted DP GET inside PG read-only; always rollback.

    The caller owns connection close. It must provision evidence from a trusted
    server source, not query, headers, env selector, or an application client.
    This API is intentionally not registered until that composition is proved.
    """
    started=False
    try:
        permit=authorize_dp_form_get(request)
        if type(profile_evidence) is not TrustedProfileEvidence or type(connection) is not AuthorityFencedConnection:raise ValueError()
        if (profile_evidence.company_id!=permit.company_id or str(UUID(profile_evidence.company_id))!=permit.company_id
            or type(profile_evidence.revision) is not int or profile_evidence.revision<0
            or not isinstance(profile_evidence.sha256,str) or not re.fullmatch(r'[0-9a-f]{64}',profile_evidence.sha256)
            or connection.company_id!=permit.company_id or connection.in_transaction):raise ValueError()
        connection._verify_binding()
        raw=connection._connection
        raw.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');started=True
        if raw.execute("SELECT current_setting('transaction_read_only')").fetchone()!=('on',):raise ValueError()
        connection._verify_binding()
        row=connection.execute('SELECT p.revision,p.version_sha256,v.profile_json FROM ledger_company_profile_projection p JOIN ledger_company_profile_versions v ON v.payload_sha256=p.version_sha256 WHERE p.singleton=1').fetchone()
        if row is None:raise ValueError()
        revision,digest,profile_json=row
        data=json.loads(profile_json)
        if not isinstance(data,dict):raise ValueError()
        _,actual=document_snapshots._encoded(data)
        if (revision!=profile_evidence.revision or digest!=profile_evidence.sha256 or actual!=digest
            or data.get('company_id')!=permit.company_id or data.get('revision')!=revision):raise ValueError()
        actor={'id':permit.actor_id,'role':request.company_membership.role.base_role,'active':1}
        params={'intent':permit.intent} if permit.intent else {}
        csrf=get_token(request)
        # Presentation hint is narrowed to this exact form. POST remains subject
        # to the original independent gateway and commit fence.
        with write_scope(lambda path,query,values: path==request.path and not query and set(values)<={'key'} and (not values.get('key') or values['key']==permit.intent)):
            rendered=progress_billing_ui.dispatch(connection,request.path,params,actor,csrf,'GET',{})
        if rendered is None or rendered.stream is not None or rendered.body is not None:raise ValueError()
        if authorize_dp_form_get(request)!=permit:raise ValueError()
        connection._verify_binding()
        return rendered
    except Exception as exc:
        raise AccessDenied('Formulir belum tersedia.') from exc
    finally:
        if started:
            try:connection._connection.execute('ROLLBACK')
            except Exception:
                connection.close()
                raise AccessDenied('Formulir belum tersedia.') from None
