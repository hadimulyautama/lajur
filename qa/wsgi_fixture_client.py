"""Synthetic in-process HTTPS WSGI transport; not a Railway ingress test."""
from http.cookies import SimpleCookie
from io import BytesIO
from urllib.parse import urlencode,urlsplit
from wsgiref.util import setup_testing_defaults

class Response:
    def __init__(self,status,headers,content):
        self.status_code=int(status.split(' ',1)[0]);self.headers=dict(headers);self.content=content
    def __getitem__(self,key):return self.headers[key]

class Client:
    def __init__(self,*,enforce_csrf_checks,HTTP_HOST,HTTP_ORIGIN):
        if not enforce_csrf_checks or HTTP_HOST!='lajur.example.test' or HTTP_ORIGIN!='https://lajur.example.test':raise ValueError('fixture ingress unavailable')
        self.cookies={}
    def _request(self,method,url,data,secure):
        if not secure:raise ValueError('fixture HTTPS unavailable')
        target=urlsplit(url)
        if target.scheme or target.netloc or not target.path.startswith('/'):raise ValueError('fixture route unavailable')
        from hosted_profile.wsgi import application
        body=urlencode(data or {}).encode('ascii') if method=='POST' else b''
        env={};setup_testing_defaults(env)
        env.update(REQUEST_METHOD=method,PATH_INFO=target.path,QUERY_STRING=target.query,SERVER_NAME='lajur.example.test',SERVER_PORT='443',REMOTE_ADDR='127.0.0.1',HTTP_HOST='lajur.example.test',HTTP_ORIGIN='https://lajur.example.test',CONTENT_TYPE='application/x-www-form-urlencoded',CONTENT_LENGTH=str(len(body)))
        env['wsgi.url_scheme']='https';env['wsgi.input']=BytesIO(body);env['HTTP_COOKIE']='; '.join(k+'='+v for k,v in self.cookies.items())
        captured=[]
        def start_response(status,headers,exc_info=None):captured.append((status,headers))
        output=application(env,start_response)
        try:content=b''.join(output)
        finally:
            if hasattr(output,'close'):output.close()
        if len(captured)!=1:raise ValueError('fixture response unavailable')
        status,headers=captured[0]
        for key,value in headers:
            if key.lower()=='set-cookie':
                parsed=SimpleCookie();parsed.load(value)
                for name,morsel in parsed.items():
                    if morsel['max-age']=='0':self.cookies.pop(name,None)
                    else:self.cookies[name]=morsel.value
        return Response(status,headers,content)
    def get(self,url,secure=False):return self._request('GET',url,None,secure)
    def post(self,url,data,secure=False):return self._request('POST',url,data,secure)
