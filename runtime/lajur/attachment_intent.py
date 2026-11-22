"""Non-publishing preflight for the shared-ledger attachment candidate.

This does not persist an intent, write a blob, create audit records or enable
the hosted upload route. Publication must be separately implemented and proved.
"""
from dataclasses import dataclass,field
import hashlib,re
from pathlib import Path
from hosted_request_binding import require_binding
from . import accounting as ac
from .local_files import _filename,_validate_content
from .security import AccessDenied,require_role
from .shared_ledger_scoped import SharedLedgerConnection,SharedLedgerDenied


@dataclass(frozen=True,repr=False)
class PreparedAttachment:
    company_id: str
    actor_id: str
    target_kind: str
    target_id: str
    filename: str
    content_type: str
    intent: str
    content_sha256: str
    byte_length: int
    payload_sha256: str
    root: Path=field(repr=False)
    content: bytes=field(repr=False)


_TARGETS={
    'ledger':"SELECT id FROM documents WHERE id=?",
    'trade':"SELECT id FROM trade_documents WHERE id=?",
    'inventory':"SELECT id FROM inventory_operations WHERE id=? AND state='posted'",
}


def prepare_attachment(conn,actor,target_kind,target_id,filename,content,intent):
    """Create an immutable in-memory proposal for an authenticated request.

    `conn` and binding come from server middleware, not request-selected role,
    tenant or filesystem path. The DB query passes through shared adapter RLS.
    The result is not an attachment and confers no authority to publish.
    """
    if not isinstance(conn,SharedLedgerConnection):raise AccessDenied('Penyimpanan tidak tersedia.')
    try:
        company=conn.company_id
        binding=require_binding(company)
        require_role(actor)
        if str(actor['id'])!=binding.user_id or binding.company_id!=company:raise AccessDenied('Akses tidak tersedia.')
        if not isinstance(target_kind,str) or target_kind not in _TARGETS or not isinstance(target_id,str) or not 0<len(target_id)<=128:raise ac.ValidationError('Dokumen tidak tersedia.')
        if not isinstance(intent,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{16,100}',intent):raise ac.ValidationError('Kunci idempotensi tidak valid.')
        safe_name=_filename(filename)
        content_type=_validate_content(safe_name,content)
        root=conn.attachment_root()
        if conn.execute(_TARGETS[target_kind],(target_id,)).fetchone() is None:raise ac.ValidationError('Dokumen tidak tersedia.')
        digest=hashlib.sha256(content).hexdigest()
        # Same canonical payload family as the existing attachment idempotency
        # logic. Persistence and collision enforcement are intentionally absent.
        payload={'document_id':target_id,'target_kind':target_kind,'filename':safe_name,
                 'sha256':digest,'length':len(content)}
        return PreparedAttachment(company,str(actor['id']),target_kind,target_id,safe_name,content_type,
                                  intent,digest,len(content),ac.canonical(payload),root,content)
    except SharedLedgerDenied:
        raise AccessDenied('Penyimpanan tidak tersedia.') from None
