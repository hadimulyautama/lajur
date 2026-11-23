"""Candidate server-owned composition. Not registered with hosted startup.

Registry is supplied only by trusted server composition, never request/env
module selection. Marker and TLS are necessary, not target-owner attestation.
No migrator credentials or fixture code are consumed by this module.
"""
from dataclasses import dataclass,field
from pathlib import Path
from uuid import UUID
import re,time
from identity_target_check import check_identity_target
from standalone_target_registry import DedicatedTarget,server_role,_NAME
from server_role_resolver import ServerRole
from pilot_catalog_guard import check_necessary_catalog

# Every field is metadata except the random synthetic/deployment marker. Its
# value is compared only in memory and never emitted in an exception or log.
_MARKER_SQL="""SELECT d.target_id::text,d.generation,c.relkind,c.relrowsecurity,
 pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),
 pg_catalog.has_table_privilege(current_user,c.oid,'SELECT'),
 pg_catalog.has_table_privilege(current_user,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES'),
 EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND
   (pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'INSERT') OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE') OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'REFERENCES'))),
 (EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(c.relacl,pg_catalog.acldefault('r',c.relowner))) x WHERE x.grantee=0)
  OR EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a CROSS JOIN LATERAL pg_catalog.aclexplode(a.attacl) x
            WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND x.grantee=0)),
 r.rolcanlogin,r.rolsuper,r.rolbypassrls
 FROM lajur_private.deployment_identity d
 JOIN pg_catalog.pg_class c ON c.oid='lajur_private.deployment_identity'::regclass
 JOIN pg_catalog.pg_roles r ON r.oid=c.relowner WHERE d.singleton IS TRUE"""

@dataclass(frozen=True,repr=False)
class Binding:
 actor: str=field(repr=False)
 company: str=field(repr=False)
 role: str=field(repr=False)
 secret: object=field(repr=False)
@dataclass(frozen=True,repr=False)
class ServerRegistry:
 target: DedicatedTarget=field(repr=False)
 target_id: str=field(repr=False)
 generation: int=field(repr=False)
 identity_role: str=field(repr=False)
 bindings: tuple=field(repr=False)
 storage_root: Path=field(repr=False)
 public_host: str=field(repr=False)
 expires_at: int=field(repr=False)
 config_sha256: str=field(repr=False)
 reader_bindings: tuple=field(default=(),repr=False)


def _uuid(value):return type(value) is str and str(UUID(value))==value

def _validate(registry):
 if (type(registry) is not ServerRegistry or type(registry.target) is not DedicatedTarget
     or not _uuid(registry.target_id) or type(registry.generation) is not int or registry.generation<1
     or not isinstance(registry.identity_role,str) or not _NAME.fullmatch(registry.identity_role)
     or type(registry.bindings) is not tuple or not registry.bindings
     or type(registry.reader_bindings) is not tuple
     or not isinstance(registry.storage_root,Path) or not registry.storage_root.is_absolute()
     or not isinstance(registry.public_host,str) or len(registry.public_host)>253
     or not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+',registry.public_host)
     or registry.public_host=='healthcheck.railway.app'
     or type(registry.expires_at) is not int or registry.expires_at<=int(time.time())
     or type(registry.config_sha256) is not str or not re.fullmatch(r'[0-9a-f]{64}',registry.config_sha256)):raise ValueError
 roles=set()
 for group in (registry.bindings,registry.reader_bindings):
  pairs=set()
  for b in group:
   if (type(b) is not Binding or not _uuid(b.actor) or not _uuid(b.company)
       or not isinstance(b.role,str) or not _NAME.fullmatch(b.role) or not callable(b.secret)
       or b.role==registry.identity_role or b.role in roles or (b.actor,b.company) in pairs):raise ValueError
   pairs.add((b.actor,b.company));roles.add(b.role)

def _marker(row,registry):
 expected=(registry.target_id,registry.generation,'r',False,False,True,False,False,False,False,False,False)
 if tuple(row or ())!=expected:raise ValueError

def _identity_marker(identity,registry):
 proof=check_identity_target(identity,registry.target,registry.identity_role)
 if proof.necessary_checks_passed is not True or proof.readiness is not False:raise ValueError
 with identity.cursor() as c:
  c.execute(_MARKER_SQL);rows=c.fetchall()
 if len(rows)!=1:raise ValueError
 _marker(rows[0],registry)

def _ledger_marker(connection,registry):
 rows=connection.execute(_MARKER_SQL).fetchall()
 if len(rows)!=1:raise ValueError
 _marker(rows[0],registry)

def _identity_connection():
 from django.db import connections
 return connections['default']

def prepare_verified(*,registry):
 """Check both target paths and construct real existing provider/ledger.

 All checks are necessary only. No readiness flag is changed. On later ledger
 opens, target, marker and catalog are checked again before use. The caller
 must supply externally attested target and fully reviewed production registry.
 """
 try:
  from standalone_release_composition import StandalonePreparedRuntime,prepare_standalone
  _validate(registry);_identity_marker(_identity_connection(),registry)
  entries=[]
  for b in registry.bindings:
   role=server_role(registry.target,b.role,b.secret)
   def checked(role=role,b=b):
    conn=None
    try:
     _validate(registry)
     conn=role.open_connection();_ledger_marker(conn,registry)
     evidence=check_necessary_catalog(conn,b.role,b.company,b.actor)
     if evidence.necessary_checks_passed is not True or evidence.readiness is not False:raise ValueError
     return conn
    except Exception:
     if conn is not None:
      try:conn.close()
      except Exception:pass
     raise ValueError('Standalone runtime unavailable') from None
   first=checked();first.close()
   entries.append((b.actor,b.company,ServerRole(b.role,checked)))
  prepared=prepare_standalone(entries=tuple(entries),storage_root=registry.storage_root,specs={})
  if type(prepared) is not StandalonePreparedRuntime:raise ValueError
  def provider(company,actor):
   try:_validate(registry);_identity_marker(_identity_connection(),registry)
   except Exception:return None
   return prepared.provider(company,actor)
  return StandalonePreparedRuntime(provider,prepared.ledger)
 except Exception:
  raise ValueError('Standalone runtime unavailable') from None
