"""Recheck the installed target marker over the verified identity TLS session."""
def verify(registry):
    from django.db import connections
    from .identity_target import verify_identity_registry
    from verified_standalone import _MARKER_SQL,_marker
    verify_identity_registry(registry)
    with connections['default'].cursor() as cursor:
        cursor.execute(_MARKER_SQL)
        rows=cursor.fetchall()
    if len(rows)!=1:raise ValueError('disposable marker unavailable')
    _marker(rows[0],registry)
