"""Compose a private review diff from *reviewed* exact native definitions.

No connection, SQL execution, migration registration, source capture or publication.
The trusted expected pins must be reviewed independently; no self-generated pins.
"""
from hashlib import sha256
from difflib import unified_diff
BASE='61987679d5485f014bedbe7dcd69594394bddddf'
ACCOUNT_LOCK='FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;'
SPECS={
 'lajur.simpan_uang_muka_pembelian70(jsonb)':(
  ' s:=lajur._snapshot_uang70(p);',
  " IF p->>'kind'='advance'AND p->>'action'='create'THEN\n  PERFORM lajur.verifikasi_default_pembelian77(p->'input','advance_account',NULL,true);\n ELSIF p->>'kind'='advance'AND p->>'action'='update'THEN\n  IF p->'input'->>'advance_account'IS DISTINCT FROM prior.payload->'input'->>'advance_account'THEN\n   RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Koreksi DP harus mempertahankan akun asal';\n  END IF;\n  PERFORM lajur._validasi_dp_pembelian77(t,p->'input'->>'advance_account');\n END IF;\n",
  "'replayed',true)"),
 'lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)':(
  " snap:=lajur._snapshot_uang_muka_pengadaan65(p_scope,p_root,p_event,p_aksi,p_data,p_asal);",
  " IF p_scope='dokumen'AND p_aksi='dp'THEN\n  PERFORM lajur.verifikasi_default_pembelian77(p_data,'akun_dp',NULL,true);\n END IF;\n",
  'RETURN p_event;'),
 'lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)':(
  " snap:=lajur._snapshot_keuangan_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);",
  " IF p_aksi='akui'THEN\n  PERFORM lajur.verifikasi_default_pembelian77(p_data,'akun_dp','akun_utang',true);\n END IF;\n",
  'RETURN p_event;'),
}

class CompositionError(ValueError):pass

def compose(captured,reviewed):
 """Return review SQL and diffs only; missing/stale native pins fail closed."""
 if type(captured)is not dict or type(reviewed)is not dict:raise CompositionError('Reviewed native metadata required')
 if captured.get('base_sha')!=BASE or reviewed.get('base_sha')!=BASE:raise CompositionError('Exact Beta143 base required')
 entries=captured.get('functions');pins=reviewed.get('functions')
 if type(entries)is not dict or type(pins)is not dict or set(entries)!=set(SPECS)or set(pins)!=set(SPECS):raise CompositionError('Exact three native function pins required')
 sql=[];diffs=[];receipts=[]
 for signature,(anchor,insert,replay_marker)in SPECS.items():
  entry=entries[signature];pin=pins[signature]
  if type(entry)is not dict or type(pin)is not dict:raise CompositionError('Malformed reviewed metadata')
  definition=entry.get('definition');attrs=entry.get('attributes')
  if type(definition)is not str or not definition.startswith('CREATE OR REPLACE FUNCTION '+signature.split('(')[0]+'('):raise CompositionError('Native pg_get_functiondef required')
  digest=sha256(definition.encode()).hexdigest()
  if pin.get('sha256')!=digest or entry.get('sha256')!=digest or entry.get('owner')!='lajur_pilot_owner' or pin.get('owner')!=entry.get('owner')or type(attrs)is not dict or pin.get('attributes')!=attrs:raise CompositionError('Native source, owner or semantic attributes changed')
  if entry.get('acl')!=pin.get('acl')or not isinstance(entry.get('acl'),list):raise CompositionError('Native ACL changed')
  if definition.count(anchor)!=1 or 'verifikasi_default_pembelian77'in definition:raise CompositionError('Hook anchor absent, repeated or already applied')
  position=definition.index(anchor)
  if replay_marker not in definition[:position]:raise CompositionError('Guard would precede canonical replay')
  if definition[:position].count(ACCOUNT_LOCK)!=1:raise CompositionError('Canonical account lock must precede the new guard')
  changed=definition[:position]+insert+definition[position:]
  if changed.replace(insert,'',1)!=definition:raise CompositionError('Unexpected change beyond guard')
  sql.append(changed.rstrip()+';')
  diffs.extend(unified_diff(definition.splitlines(True),changed.splitlines(True),fromfile=signature+'@143',tofile=signature+'@77-private'))
  receipts.append(dict(signature=signature,old_sha256=digest,new_sha256=sha256(changed.encode()).hexdigest(),status='COMPOSED_REVIEW_ONLY_NOT_NATIVE_VERIFIED'))
 return dict(sql='\n\n'.join(sql),diff=''.join(diffs),functions=receipts,status='PRIVATE_REVIEW_ONLY',release_ready=False)
