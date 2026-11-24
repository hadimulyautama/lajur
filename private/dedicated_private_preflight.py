"""Read-only dedicated private listener preflight; never opens a listener.

Run under the guarded local admin session. The returned unsigned plan contains
no passwords or private keys and must be independently inspected and signed by
an authorized operator before the separate private runtime can consume it.
"""
import hashlib,socket,time
from pathlib import Path
from deployment_evidence import _json,_read,_verify_signature
import dedicated_socket_startup as startup
import dedicated_private_startup as private
from dedicated_role_readiness import check as check_credentials
from private_preflight import _binding


def prepare(admin,registry,context,values):
    check_credentials(admin,registry,context)
    roles=context.roles_for(registry)
    statement=startup._decode(values,'LAJUR_PG_STARTUP_STATEMENT_B64',32768)
    signature=startup._decode(values,'LAJUR_PG_STARTUP_SIGNATURE_B64',8192)
    public=startup._decode(values,'LAJUR_PG_STARTUP_SIGNER_B64',16384)
    key_pin=_read('/usr/local/share/lajur','startup-signer.sha256',0,128).decode('ascii').strip()
    binary_pin=_read('/usr/local/share/lajur','startup-openssl.sha256',0,128).decode('ascii').strip()
    _verify_signature('/usr/bin/openssl',binary_pin,public,key_pin,statement,signature)
    source_sha=hashlib.sha256(_read('/app','SOURCE-CANDIDATE.json',0,1048576)).hexdigest()
    signed=startup._statement(statement,values,source_sha,int(time.time()))
    anchor=_json(_read('/run/lajur-release','release.json',0,8192));startup._anchor_matches(signed,anchor)
    if (anchor['target_host']!=context.target.host or anchor['ca_sha256']!=context.target.ca_sha256
        or signed['system_identifier']!=context.target.system_identifier):raise ValueError('private preflight unavailable')
    plan=dict(version=1,purpose='lajur-dedicated-private-v1',
              **{field:signed[field] for field in ('project','environment','service','volume_name','volume_id','system_identifier','source_sha256')},
              host=context.target.host,ca_sha256=context.target.ca_sha256,roles=list(roles),
              checks=dict(catalog=True,scram_roles=True,tls_material=True,private_interface=True),
              issued_at=int(time.time()),expires_at=int(time.time())+86400)
    private._tls(plan)
    dns={row[4][0] for row in socket.getaddrinfo(plan['host'],5432,socket.AF_INET6,socket.SOCK_STREAM)}
    _binding(dns,Path('/proc/net/if_inet6').read_text().splitlines())
    context.recheck(context.target.receipt)
    return plan
