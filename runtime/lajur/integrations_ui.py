"""Integration is unavailable in this reviewed packaging boundary."""
from .operations_ui import UIResult

def dispatch(conn,path,params,user,csrf,method,values):
    if path == "/integration-contracts" or path.startswith("/integration-contracts/"):
        return UIResult(status="503 Service Unavailable",body=b"Integrasi belum tersedia.",content_type="text/plain; charset=utf-8",headers=[("Cache-Control","no-store")])
    return None
