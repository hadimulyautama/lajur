"""Review-only pending-intent repository; no hosted route or schema installer.

The schema and RLS are a prerequisite, not supplied by this module. Pending
records are not visible attachments and this module never writes or deletes a
blob, publishes metadata, or records an audit event.
"""
from .attachment_intent import prepare_attachment
from .attachment_pending import PendingAttachment, check_pending
from .shared_ledger_scoped import SharedLedgerConnection, CommitOutcomeUnknown
from .security import AccessDenied


class PendingRepository:
    def __init__(self, conn):
        if not isinstance(conn, SharedLedgerConnection):
            raise AccessDenied('Lampiran tidak tersedia.')
        self.conn = conn

    def reserve(self, actor, target_kind, target_id, filename, content, intent):
        """Commit or read one tenant-bound pending identity, without a blob.

        A returned pending state is not an authorization to publish. Never
        retry automatically after CommitOutcomeUnknown; reconcile on a fresh,
        independently authenticated request. Call only with an idle dedicated
        server-selected connection.
        """
        conn = self.conn
        if conn.in_transaction:
            raise AccessDenied('Lampiran tidak tersedia.')
        try:
            conn.execute('BEGIN')
            plan = prepare_attachment(conn, actor, target_kind, target_id, filename, content, intent)
            conn._verify_binding()
            raw = conn._connection
            raw.execute('''INSERT INTO lajur_ledger.attachment_pending
              (company_id,actor_id,target_kind,target_id,intent,filename,content_type,
               content_sha256,byte_length,payload_sha256)
              VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
              ON CONFLICT (company_id,intent) DO NOTHING''',
              (plan.company_id,plan.actor_id,plan.target_kind,plan.target_id,plan.intent,
               plan.filename,plan.content_type,plan.content_sha256,plan.byte_length,plan.payload_sha256))
            row = raw.execute('''SELECT company_id::text,actor_id,target_kind,target_id,intent,
              filename,content_type,content_sha256,byte_length,payload_sha256,status,attachment_id
              FROM lajur_ledger.attachment_pending WHERE company_id=%s AND intent=%s''',
              (plan.company_id,plan.intent)).fetchone()
            if row is None:
                raise AccessDenied('Lampiran tidak tersedia.')
            state = check_pending(plan, PendingAttachment(*row))
            conn.commit()
            return state
        except CommitOutcomeUnknown:
            # The connection is closed by commit(); its result must be
            # reconciled, not retried or treated as definitely rolled back.
            raise
        except BaseException:
            try:
                conn.rollback()
            except Exception:
                conn.close()
            raise
