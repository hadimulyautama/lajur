"""Review-only identity checks for a future attachment publication protocol.

These functions neither access storage nor authorize publication. A caller
must obtain the row under a database lock, reauthorize at commit, and verify
the blob before writing actual attachment and audit records. No route uses
this module and no pending table is installed by it.
"""
from dataclasses import dataclass

from .attachment_intent import PreparedAttachment
from .security import AccessDenied


@dataclass(frozen=True, repr=False)
class PendingAttachment:
    company_id: str
    actor_id: str
    target_kind: str
    target_id: str
    intent: str
    filename: str
    content_type: str
    content_sha256: str
    byte_length: int
    payload_sha256: str
    status: str
    attachment_id: str | None


def check_pending(plan: PreparedAttachment, row: PendingAttachment) -> str:
    """Match all server-bound fields; never infer tenant from a content hash.

    A return value is not permission to publish or download. It describes only
    whether a locked row is a candidate for publication or an idempotent retry.
    """
    if type(plan) is not PreparedAttachment or type(row) is not PendingAttachment:
        raise AccessDenied('Lampiran tidak tersedia.')
    fields = ('company_id', 'actor_id', 'target_kind', 'target_id', 'intent',
              'filename', 'content_type', 'content_sha256', 'byte_length', 'payload_sha256')
    if any(getattr(plan, name) != getattr(row, name) for name in fields):
        raise AccessDenied('Lampiran tidak tersedia.')
    if row.status == 'pending' and row.attachment_id is None:
        return 'pending'
    if row.status == 'published' and type(row.attachment_id) is str and row.attachment_id:
        return 'published'
    raise AccessDenied('Lampiran tidak tersedia.')
