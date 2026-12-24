"""Supervise only this web process and its bounded loopback Rust companion."""
import base64,http.client,os,signal,socket,subprocess,sys,threading,time
from pathlib import Path
from uuid import uuid4
from .recovery_boundary434 import server_target

BINARY='/app/bin/lajur-api'
KEEP=('PATH','LANG','LC_ALL','LAJUR_DB_HOST','LAJUR_DB_NAME','LAJUR_DB_CA',
      'LAJUR_ROLE_PASSWORDS_JSON','RAILWAY_PROJECT_ID','RAILWAY_ENVIRONMENT_ID',
      'LAJUR_DB_SERVICE_ID')
def child_environment(values,key,boot,port):
    # No ambient PG*, database owner/password, System credentials, cookies,
    # proxy or unrelated service configuration enters the Rust process.
    result={k:values[k]for k in KEEP if k in values}
    result.update(LAJUR_INTERNAL_KEY=key,LAJUR_INTERNAL_BOOT=boot,
                  LAJUR_RECEIVING_INTERNAL_PORT=str(port))
    return result

def available_port():
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM)as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]

def stop_child(child,grace_seconds=8):
    if child is None or child.poll()is not None:return
    try:os.killpg(child.pid,signal.SIGTERM)
    except ProcessLookupError:return
    try:child.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        if child.poll()is None:
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
        child.wait(timeout=2)

def wait_api(child,port,stop):
    deadline=time.monotonic()+10
    while time.monotonic()<deadline and not stop.is_set():
        if child.poll()is not None:return False
        connection=http.client.HTTPConnection('127.0.0.1',port,timeout=.3)
        try:
            connection.request('GET','/up',headers={'Accept':'application/json'})
            response=connection.getresponse();body=response.read(1025)
            if response.status==200 and len(body)<=1024:return True
        except(OSError,http.client.HTTPException):pass
        finally:connection.close()
        stop.wait(.1)
    return False

def serve(web_port):
    binary=Path(BINARY)
    if not binary.is_file()or not os.access(binary,os.X_OK):
        raise SystemExit('Runtime Penerimaan Barang belum tersedia.')
    stop=threading.Event();children=[];handlers={};web=None
    def ending(signum,frame):stop.set()
    for sig in(signal.SIGTERM,signal.SIGINT,signal.SIGHUP):
        handlers[sig]=signal.signal(sig,ending)
    try:
        key=base64.urlsafe_b64encode(os.urandom(32)).rstrip(b'=').decode('ascii')
        boot=uuid4().hex;port=available_port()
        os.environ.update(LAJUR_INTERNAL_KEY=key,LAJUR_INTERNAL_BOOT=boot,
                          LAJUR_RECEIVING_INTERNAL_PORT=str(port))
        api=subprocess.Popen([str(binary)],env=child_environment(os.environ,key,boot,port),start_new_session=True)
        children.append(api)
        if not wait_api(api,port,stop):
            raise SystemExit('Runtime Penerimaan Barang belum siap.')
        web=subprocess.Popen([sys.executable,'-B','-m','uvicorn',*server_target(),
                              '--host','0.0.0.0','--port',str(web_port)],start_new_session=True)
        children.append(web)
        while not stop.wait(.2):
            if any(child.poll()is not None for child in children):
                raise SystemExit('Salah satu runtime berhenti; pasangan dihentikan untuk pemulihan.')
    finally:
        # Drain web requests first (transport <=12s), then the existing
        # four-worker shutdown budget22s. Keep API alive through this drain.
        for child in reversed(children):stop_child(child,40 if child is web else 8)
        for sig,handler in handlers.items():signal.signal(sig,handler)
