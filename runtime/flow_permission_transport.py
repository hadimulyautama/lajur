"""Unwired HTTPS client for a *proposed* Flow wire contract.

Flow has no HTTP endpoint yet. No runtime settings, credentials, tenant from
browser headers, or production authority are configured here. Do not enable
hosted startup on the basis of this candidate.
"""
import asyncio
import json
import re
import ssl
from asgiref.sync import async_to_sync
from flow_endpoint_contract import Endpoint, Response, VERSION

MAX_REQUEST=8192
MAX_HEADERS=8192
MAX_RESPONSE=4096


def _pairs(pairs):
    out={}
    for key,value in pairs:
        if key in out: raise ValueError('duplicate field')
        out[key]=value
    return out


class StrictHTTPSTransport:
    """HTTPS only, no redirect, bounded bytes and one cooperative deadline.

    The connector uses an injected server-configured TLS context and requires
    an exact endpoint/peer name match. No default trust, fallback to HTTP,
    certificate bypass, or redirect exists. Production trust remains untested.
    """
    def __init__(self,endpoint,timeout,context,peer_hostname):
        if (not isinstance(endpoint,Endpoint) or len(endpoint.path)>1024 or type(timeout) not in (float,int)
                or not 0.05<=timeout<=10 or not isinstance(context,ssl.SSLContext)
                or peer_hostname!=endpoint.host or context.minimum_version<ssl.TLSVersion.TLSv1_2):
            raise ValueError('transport configuration invalid')
        self._endpoint=endpoint
        self._timeout=float(timeout)
        self._context=context
        if self._context.check_hostname is not True or self._context.verify_mode!=ssl.CERT_REQUIRED:
            raise ValueError('TLS verification unavailable')

    async def _open(self,context):
        endpoint=self._endpoint
        return await asyncio.open_connection(endpoint.host,endpoint.port,ssl=context,
                                             server_hostname=endpoint.host,limit=MAX_HEADERS)

    async def exchange(self,body):
        if type(body) is not bytes or not 0<len(body)<=MAX_REQUEST:
            raise ValueError('request size invalid')
        async with asyncio.timeout(self._timeout):
            context=self._context
            if (context.check_hostname is not True or context.verify_mode!=ssl.CERT_REQUIRED
                    or context.minimum_version<ssl.TLSVersion.TLSv1_2):
                raise ValueError('TLS verification unavailable')
            reader,writer=await self._open(context)
            try:
                e=self._endpoint
                headers=(f'POST {e.path} HTTP/1.1\r\nHost: {e.host}:{e.port}\r\n'
                         f'Content-Type: application/json\r\nContent-Length: {len(body)}\r\n'
                         'Connection: close\r\n\r\n').encode('ascii')
                writer.write(headers+body)
                await writer.drain()
                raw=await reader.readuntil(b'\r\n\r\n')
                if len(raw)>MAX_HEADERS: raise ValueError('headers too large')
                lines=raw[:-4].split(b'\r\n')
                match=re.fullmatch(rb'HTTP/1\.[01] ([0-9]{3})(?: [\x20-\x7e]*)?',lines[0])
                if not match or match.group(1)!=b'200': raise ValueError('response denied')
                parsed={}
                for line in lines[1:]:
                    name,sep,value=line.partition(b':')
                    if (not sep or not re.fullmatch(rb'[!#$%&\x27*+.^_`|~0-9A-Za-z-]+',name)
                            or re.search(rb'[\x00-\x08\x0a-\x1f\x7f]',value)):
                        raise ValueError('invalid header')
                    name=name.lower()
                    if name in parsed: raise ValueError('duplicate header')
                    parsed[name]=value.strip()
                if b'transfer-encoding' in parsed: raise ValueError('unsupported transfer')
                length=parsed.get(b'content-length',b'')
                if not re.fullmatch(rb'(?:0|[1-9][0-9]{0,3})',length) or int(length)>MAX_RESPONSE:
                    raise ValueError('invalid response length')
                content_type=parsed.get(b'content-type',b'').lower()
                if content_type not in (b'application/json',b'application/json; charset=utf-8'):
                    raise ValueError('invalid response type')
                return await reader.readexactly(int(length))
            finally:
                writer.close()


class PermissionClient:
    def __init__(self,transport,sign_query,timeout):
        if (not isinstance(transport,StrictHTTPSTransport) or not callable(sign_query)
                or type(timeout) not in (int,float) or not 0.05<=timeout<=10):
            raise ValueError('permission client configuration invalid')
        self._transport=transport; self._sign=sign_query; self._timeout=float(timeout)

    async def read_permission(self,company_id,user_id):
        """Call only with IDs resolved from server-owned one-to-one bindings."""
        try:
            if any(type(x) is not int or not 0<x<=2147483647 for x in (company_id,user_id)):
                return Response(503,False)
            async with asyncio.timeout(self._timeout):
                query={'version':VERSION,'company_id':company_id,'user_id':user_id}
                proof=await self._sign(query.copy())
                if type(proof) is not dict: return Response(503,False)
                # Proposed HTTP envelope. Flow's existing proof/query objects
                # stay unchanged; this wire framing is not yet agreed.
                raw=json.dumps({'query':query,'proof':proof},sort_keys=True,separators=(',',':'),
                               ensure_ascii=True,allow_nan=False).encode('ascii')
                content=await self._transport.exchange(raw)
                body=json.loads(content.decode('utf-8'),object_pairs_hook=_pairs)
                if (type(body) is not dict or set(body)!={'version','allowed'}
                        or body['version']!=VERSION or type(body['allowed']) is not bool):
                    return Response(503,False)
                return Response(200,body['allowed'])
        except Exception:
            return Response(503,False)

    def sync_reader(self):
        """Adapter for the existing synchronous server-side provider factory."""
        return async_to_sync(self.read_permission)
