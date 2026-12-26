"""Compile the combined cash + asset/period read catalogue, not an activation.
Source reference is constructed in a rolled-back transaction in the genuine
owned fixture, reapplied and compared independently before recording expectations.
Never reads Beta, business exports, tokens, flags-as-authority or a naked live hash.
"""
import hashlib,json,re
from pathlib import Path
def run(ctx):
 import native_startup75 as setup
 from psycopg.types.json import Jsonb
 from app import pajak_pasangan_startup as source75
 assert ctx['reference']['source_sha256']=='6ae637e423b65e0d80410d8deb07087e98b207640c443a85c8001408270d9051'
 assert ctx['catalogue_sha256']=='07b14090b4fabbbf90bcc29494e668eb41d743456195dbbf2b8ecfa864015c56'
 path=Path('/qa108/src/backend/migrations/pending_cash_projection.sql');raw=path.read_bytes()
 assert hashlib.sha256(raw).hexdigest()=='b32c06254e475a6fdb1498995b413a972cb40b8cf703a50045c163bdcdffea71'
 check=ctx['check']
 with setup.admin()as c:
  baseline_rows=c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()
  before_ledger=c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
  before=c.execute('SELECT lajur._metadata_penyesuaian108(NULL)').fetchone()[0]
  # The independently source-compiled component reference already matched before
  # any callback. Cash source belongs to the same proposed combined successor.
  assert all(before.get(k)==v for k,v in ctx['reference']['objects'].items())
  c.execute('BEGIN');c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)')
  c.execute(raw.decode());expected=c.execute('SELECT lajur._metadata_penyesuaian108(NULL)').fetchone()[0];c.execute('ROLLBACK')
  check('cash projection reference compiled and rolled back with original catalogue restored',c.execute('SELECT lajur._metadata_penyesuaian108(NULL)').fetchone()[0]==before)
  c.execute('BEGIN');c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)');c.execute(raw.decode())
  actual=c.execute('SELECT lajur._metadata_penyesuaian108(NULL)').fetchone()[0]
  check('independent combined reapplication equals full closed reference metadata',actual==expected and not set(before)-set(actual))
  changed={k:v for k,v in expected.items()if before.get(k)!=v}
  assert changed and all(v.get('owner')=='lajur_pilot_owner'for v in changed.values())
  for name,v in changed.items():
   if name in before:assert v.get('acl')==before[name].get('acl'),'Unexpected public access delta: '+name
  c.execute('RESET ROLE') # Compare financial facts with the SAME authenticated fixture admin; FORCE RLS owner scope is not this baseline.
  assert c.execute('SELECT current_user,session_user').fetchone()==('postgres','postgres')
  check('cash owner/source adapter retains existing public ACL and canonical data',c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()==before_ledger and c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()==baseline_rows)
  c.execute('COMMIT')
  # These are the SAME static metadata query/parameter inputs used by the
  # verified75 source contract. A changed NULL/boolean is a real gap, not an
  # acceptable expected value to freeze into readiness.
  c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
  observed=[];unresolved=[]
  for query,params,old_expected in source75.catalogue_checks():
   row=c.execute(query,params).fetchone()
   item=dict(params=params,query_sha256=hashlib.sha256(query.encode()).hexdigest(),baseline_expected=old_expected,combined_observed=row[0]if row and len(row)==1 else None)
   if not row or len(row)!=1 or(row[0]!=old_expected and not(type(row[0])is str and re.fullmatch('[0-9a-f]{64}',row[0]))):unresolved.append(item['query_sha256'])
   observed.append(item)
  objects=dict(ctx['reference']['objects'])
  objects.update(changed)
  # The code-generated checking hook itself is also an immutable source input.
  for name,value in actual.items():
   if name.startswith('function:lajur._kontrak_shared_penyesuaian_aset('):objects[name]=value
  reference_sha=c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')",(Jsonb(objects),)).fetchone()[0]
  check('component checking guard remains valid after read-only cash integration',c.execute('SELECT lajur.kontrak_penyesuaian_aset()').fetchone()==('asset-adjustment/prospective-components/v1',))
  source_inputs=dict(ctx['reference']['source_inputs']);source_inputs['backend/migrations/pending_cash_projection.sql']=hashlib.sha256(raw).hexdigest()
  return dict(status='REFERENCE_CALIBRATION_ONLY_NOT_FINAL_SUCCESSOR',combined_source_inputs=source_inputs,combined_source_key=hashlib.sha256(json.dumps(source_inputs,sort_keys=True,separators=(',',':')).encode()).hexdigest(),controlled_objects=objects,catalogue_sha256=reference_sha,old75_query_expectations=observed,unresolved_query_digests=unresolved,source_registry_rows=baseline_rows,fixture_ledger_preserved=True,scope='Independent reference/reapply on owned source75; no production observation or registry marker',release_ready=False)
