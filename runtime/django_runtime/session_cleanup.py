"""Remove one domain session atomically using existing ledger privileges."""
from lajur.db import transaction

_HELD = b'Status permintaan perlu diperiksa petugas berwenang. Jangan kirim ulang.'

def clear_ledger_session(conn,token_hash):
    with transaction(conn):
        conn.execute('DELETE FROM sessions WHERE token_hash=?',(token_hash,))

def hide_result_after_denied_cleanup(response):
    """Opaque response: never expose document, amount, redirect or cookies."""
    response.status_code=409
    for name in list(response.headers):del response.headers[name]
    response['Content-Type']='text/plain; charset=utf-8'
    response['Cache-Control']='no-store'
    response.cookies.clear()
    if response.streaming:response.streaming_content=(_HELD,)
    else:response.content=_HELD
