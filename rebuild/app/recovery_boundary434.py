"""First-party recovery mutation boundary around the unchanged canonical app.

No authentication/session/CSRF/tenant implementation lives here. /login, /perusahaan and /logout are the canonical POST session actions;
/keluar remains the canonical confirmation GET. All other unsafe
methods fail before dispatch, including contacts, product status and private-hop
proxy commands. Actual normal/recovery runtime approval and smoke are required.
"""
import json,os
MODE='readonly-v1'
SESSION_ACTIONS=frozenset(('/login','/perusahaan','/logout'))
def server_target():
    value=os.environ.get('LAJUR_RECOVERY_MODE')
    if value is None:return ['app.main:app']
    if value!=MODE:raise RuntimeError('Unknown recovery mode')
    return ['app.recovery_boundary434:create_app','--factory']
class MutationBoundary:
    def __init__(self, app):self.app=app
    async def __call__(self,scope,receive,send):
        kind=scope['type']
        if kind=='websocket':
            await send({'type':'websocket.close','code':1008});return
        if kind!='http':
            await self.app(scope,receive,send);return
        method=scope.get('method','').upper()
        session_action=(method=='POST' and scope.get('path') in SESSION_ACTIONS
                        and scope.get('raw_path')==scope['path'].encode('ascii'))
        if method in ('GET','HEAD','OPTIONS') or session_action:
            await self.app(scope,receive,send);return
        body=json.dumps({'error':{'code':'recovery_readonly',
             'message':'Mode pemulihan hanya mengizinkan pembacaan. Perubahan belum dikirim.'}},
             separators=(',',':')).encode()
        await send({'type':'http.response.start','status':503,'headers':[
             (b'content-type',b'application/json; charset=utf-8'),
             (b'cache-control',b'no-store'),(b'content-length',str(len(body)).encode())]})
        await send({'type':'http.response.body','body':body})
def create_app():
    if os.environ.get('LAJUR_RECOVERY_MODE')!=MODE:raise RuntimeError('Recovery mode not selected')
    # Only the official service invokes the canonical ASGI factory. Unit tests
    # exercise the boundary alone and never import protected host dependencies.
    from .main import app
    return MutationBoundary(app)
