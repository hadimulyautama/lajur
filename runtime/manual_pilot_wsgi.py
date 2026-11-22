"""Dedicated web entrypoint; all requests fail closed until trust is ready."""
from manual_pilot_bootstrap import start_process


def _unready(environ,start_response):
    body=b'{"status":"not ready"}'
    start_response('503 Service Unavailable', [('Content-Type','application/json'),
        ('Content-Length',str(len(body))),('Cache-Control','no-store')])
    return [body]


try:
    application=start_process()
except Exception:
    # Never report exception details or expose a partially configured Django app.
    application=_unready
