"""Closed Railway build candidate. No DB, settings, data or app startup.

The full 0.26 runtime has not passed hosted admission, writer and recovery
acceptance. No environment value can enable business routes in this artifact.
"""
def application(environ, start_response):
    if environ.get('PATH_INFO') == '/live' and environ.get('REQUEST_METHOD') in ('GET','HEAD'):
        status='200 OK';body=b'{"status":"alive"}'
    else:
        status='503 Service Unavailable';body=b'{"status":"not ready"}'
    headers=[('Content-Type','application/json'),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Content-Length',str(len(body)))]
    start_response(status,headers)
    return [b'' if environ.get('REQUEST_METHOD')=='HEAD' else body]
