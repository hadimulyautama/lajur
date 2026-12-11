"""Seal six effective73 body patches; no database execution or migration claim."""
from pathlib import Path
import json,re,hashlib
R=Path(__file__).resolve().parents[2];Q=R/'docs/qa/direct_return74';source=Q/'PAYMENT73-FUNCTIONS.json'
assert hashlib.sha256(source.read_bytes()).hexdigest()=='5a99f3b894ee16594ab4a917a1a3dbb195a3b7b66fbd2ed0e1461e49174cd611'
rows=json.loads(source.read_text());changes=[]
configs=[
 ('lajur.bayar_item_biaya(',r' SELECT \* INTO c FROM lajur\.konteks_pembayaran_biaya.*?RETURN c\.jurnal_id; END IF;',2,'expense_pay',"jsonb_build_array('bayar',p_id,p_urutan,aktor,isi)",'tenant','aktor','p_kunci','PERFORM lajur.cek_konteks_bayar_biaya();RETURN replay74;'),
 ('lajur.balik_pembayaran_item_biaya(',r' SELECT \* INTO c FROM lajur\.konteks_pembayaran_biaya.*?RETURN c\.jurnal_id; END IF;',2,'expense_reverse',"jsonb_build_array('balik',p_dokumen,p_pembayaran,aktor,isi)",'tenant','aktor','p_kunci','PERFORM lajur.cek_konteks_bayar_biaya();RETURN replay74;'),
 ('lajur._simpan_pembayaran27(',r' SELECT \* INTO receipt FROM lajur\.pembayaran_pembelian.*?RETURN receipt\.id;\n END IF;',2,'purchase_payment','jsonb_build_array(a,payload)','t','a','p_key','RETURN replay74;'),
 ('lajur.koreksi_penerimaan_jasa(',r' SELECT \* INTO receipt FROM lajur\.koreksi_penerimaan_jasa.*?RETURN receipt\.pengganti_id;\n END IF;',2,'service_correct','jsonb_build_array(a,isi)','t','a','p_key','RETURN replay74;'),
 ('lajur.simpan_penerimaan47(',r' SELECT \* INTO known FROM lajur\.peristiwa_penjualan47.*?RETURN known\.id;\n END IF;',2,'sales_receive',"jsonb_build_array(p_akar,'penerimaan',body,a,session_user::name,role_id)",'t','a','p_key','RETURN replay74;'),
]
for prefix,pattern,count,kind,expected,t,a,key,ret in configs:
 row=next(v for v in rows if v['signature'].startswith(prefix));src=row['source'];matches=list(re.finditer(pattern,src,re.S));assert len(matches)==count,(prefix,len(matches));patches=[]
 # Span-addressed substitution is done once locally; runtime verifies each exact
 # whole source hash and preserves all function attributes/OID/ACL.
 modified=src
 for i,m in reversed(list(enumerate(matches))):
  phase='before_lock'if i==0 else'after_lock';new=f" replay74:=lajur._replay_pelunasan74('{kind}',{t},{a},{key},{expected},'{phase}');\n IF replay74 IS NOT NULL THEN {ret}END IF;"
  modified=modified[:m.start()]+new+modified[m.end():]
 assert modified.count('DECLARE ')==1
 modified=modified.replace('DECLARE ','DECLARE replay74 uuid;',1)
 assert 'SELECT * INTO c FROM lajur.konteks_pembayaran_biaya'not in modified
 changes.append(dict(signature=row['signature'],source_sha256=row['source_sha256'],old=src,new=modified,replay_calls=count))
row=next(v for v in rows if v['signature'].startswith('lajur.terima_faktur_jasa('));anchor="replay:=lajur.hasil_faktur_jasa(t,a,id_faktur,kunci,'terima',input_data);";assert row['source'].count(anchor)==1
replacement="replay:=lajur._replay_pelunasan74('service_receive',t,a,kunci,jsonb_build_array(id_faktur,a,'terima',input_data),'after_lock');"
changes.append(dict(signature=row['signature'],source_sha256=row['source_sha256'],old=row['source'],new=row['source'].replace(anchor,replacement),replay_calls=1))
assert len(changes)==6 and sum(x['replay_calls']for x in changes)==11
ignored=['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl','prosrc']
for change in changes:
 row=next(v for v in rows if v['signature']==change['signature']);attrs=row['attributes']
 assert attrs['proallargtypes']is None and attrs['proargmodes']is None and attrs['prosqlbody']is None
 change['semantic_attributes']={k:v for k,v in attrs.items()if k not in ignored}
 change['semantic_attributes']['proacl']=sorted(attrs['proacl']if attrs['proacl']is not None else ['lajur_pilot_owner=X/lajur_pilot_owner','=X/lajur_pilot_owner'])
 change['owner']='lajur_pilot_owner';change['language']='plpgsql';change['result']='uuid'

payload=json.dumps(changes,ensure_ascii=False);assert '$bridge_replay74$'not in payload and '$sealed74$'not in payload
sql='''-- Generated from exact73 definitions, no schema/fact writes. Not a standalone installer.
SET LOCAL ROLE lajur_pilot_owner;
DO $bridge_replay74$
DECLARE change jsonb;src text;definition text;attrs jsonb;after_attrs jsonb;semantic_attrs jsonb;f oid;
BEGIN
 FOR change IN SELECT * FROM jsonb_array_elements($sealed74$PAYLOAD$sealed74$::jsonb)LOOP
  SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p WHERE p.oid=to_regprocedure(change->>'signature');
  f:=to_regprocedure(change->>'signature');
  SELECT (to_jsonb(p)-ARRAY['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl','prosrc'])
    ||jsonb_build_object('proacl',ARRAY(SELECT a::text FROM unnest(coalesce(p.proacl,acldefault('f',p.proowner)))a ORDER BY a::text))
  INTO STRICT semantic_attrs FROM pg_proc p WHERE p.oid=f;
  IF semantic_attrs IS DISTINCT FROM change->'semantic_attributes'
   OR(SELECT pg_get_userbyid(proowner) FROM pg_proc WHERE oid=f)IS DISTINCT FROM change->>'owner'
   OR(SELECT l.lanname FROM pg_proc p JOIN pg_language l ON l.oid=p.prolang WHERE p.oid=f)IS DISTINCT FROM change->>'language'
   OR pg_get_function_result(f)IS DISTINCT FROM change->>'result' THEN
   RAISE EXCEPTION 'Financial replay74 semantic attributes drifted: %',change->>'signature';END IF;
  IF src IS DISTINCT FROM change->>'old'OR encode(sha256(convert_to(src,'UTF8')),'hex')IS DISTINCT FROM change->>'source_sha256' THEN
   RAISE EXCEPTION 'Exact73 replay bridge input differs: %',change->>'signature';END IF;
  --0020 protects this reader GUC. Only its original installer may preserve it.
  IF change->>'signature'='lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)'THEN
   IF session_user<>'postgres'OR NOT EXISTS(SELECT FROM pg_roles WHERE rolname=session_user AND rolsuper)THEN
    RAISE EXCEPTION 'Protected Jasa20 replacement requires its authorized installer';END IF;
   EXECUTE 'SET LOCAL ROLE postgres';
  END IF;
  EXECUTE replace(definition,src,change->>'new');
  IF change->>'signature'='lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)'THEN
   EXECUTE 'SET LOCAL ROLE lajur_pilot_owner';
   IF current_user<>'lajur_pilot_owner'THEN RAISE EXCEPTION 'Installer role did not return to function owner';END IF;
  END IF;
  SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure(change->>'signature');
  IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Financial replay74 attributes changed: %',change->>'signature';END IF;
 END LOOP;
END $bridge_replay74$;
'''.replace('PAYLOAD',payload)
p=R/'backend/migrations/0074_financial_replay_bridge.sql';p.write_text(sql)
proof=dict(status='PASS_SEALED_SOURCE_TRANSFORM_ONLY_NOT_DATABASE_QA',source_capture_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),bridge_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),functions=[{k:x[k]for k in ['signature','source_sha256','replay_calls']}for x in changes],full_ci=False,database_applied=False)
(Q/'REPLAY74-BRIDGE-COMPILE.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof))
