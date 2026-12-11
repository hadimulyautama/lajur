"""Extend the closed native56 dispatcher; preserve identity, ACL and SQL shape.
The complete fragment binds typed create and preview; correction and deletion remain within the same closed dispatcher.
"""
from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parents[2];p=W/'docs/qa/direct_return74/UNBILLED74-ENTRY-PREDECESSORS.json'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='ed44ef97309daafa283c6b9d0d5b3dc37eddb595ee86f98fca9d6967bde21e37'
r,=[r for r in json.loads(p.read_text())['functions']if r['name']=='permintaan_penjualan56'];s=r['body']
a=" WHEN 'pratinjau_retur47' THEN allowed:="
b=""" WHEN 'pratinjau_retur_sumber74' THEN allowed:=ARRAY['source','akar','raw']::text[];required:=ARRAY['source','akar','raw']::text[];nullable:=ARRAY[]::text[];types:='{"source":"raw","akar":"uuid","raw":"raw"}'::jsonb;result_kind:='preview';
"""+a
assert s.count(a)==1;s=s.replace(a,b)
a=" WHEN 'pratinjau_retur47' THEN result:="
b=""" WHEN 'pratinjau_retur_sumber74' THEN result:=lajur.pratinjau_retur_sumber74(p_payload->'source',(p_payload->>'akar')::uuid,p_payload->'raw');
"""+a
assert s.count(a)==1;s=s.replace(a,b)
a=" WHEN 'simpan_retur47' THEN allowed:="
b=""" WHEN 'simpan_retur_sumber74' THEN allowed:=ARRAY['source','akar','key','raw','fp']::text[];required:=ARRAY['source','akar','key','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"source":"raw","akar":"uuid","key":"uuid","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
"""+a
assert s.count(a)==1;s=s.replace(a,b)
a=" WHEN 'simpan_retur47' THEN event_id:="
b=""" WHEN 'simpan_retur_sumber74' THEN event_id:=lajur.simpan_retur_sumber74(p_payload->'source',(p_payload->>'akar')::uuid,(p_payload->>'key')::uuid,p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
"""+a
assert s.count(a)==1;s=s.replace(a,b)
a=" WHEN 'pratinjau_koreksi_retur47' THEN allowed:="
b=""" WHEN 'pratinjau_koreksi_retur_sumber74' THEN allowed:=ARRAY['source','akar','revisi','aksi','raw']::text[];required:=ARRAY['source','akar','revisi','aksi','raw']::text[];nullable:=ARRAY[]::text[];types:='{"source":"raw","akar":"uuid","revisi":"positive_int","aksi":"action","raw":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_koreksi_retur_sumber74' THEN allowed:=ARRAY['source','akar','revisi','key','aksi','raw','fp']::text[];required:=ARRAY['source','akar','revisi','key','aksi','raw','fp']::text[];nullable:=ARRAY[]::text[];types:='{"source":"raw","akar":"uuid","revisi":"positive_int","key":"uuid","aksi":"action","raw":"raw","fp":"fp"}'::jsonb;result_kind:='event';
"""+a
assert s.count(a)==1;s=s.replace(a,b)
a=" WHEN 'pratinjau_koreksi_retur47' THEN result:="
b=""" WHEN 'pratinjau_koreksi_retur_sumber74' THEN result:=lajur.pratinjau_koreksi_retur_sumber74(p_payload->'source',(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,p_payload->>'aksi',p_payload->'raw');
 WHEN 'simpan_koreksi_retur_sumber74' THEN event_id:=lajur.simpan_koreksi_retur_sumber74(p_payload->'source',(p_payload->>'akar')::uuid,(p_payload->>'revisi')::integer,(p_payload->>'key')::uuid,p_payload->>'aksi',p_payload->'raw',p_payload->>'fp');result:=to_jsonb(event_id::text);
"""+a
assert s.count(a)==1;s=s.replace(a,b)
# Typed API operations remain inside this same closed authorization dispatcher.
a=" WHEN 'pratinjau_retur47' THEN allowed:="
b=""" WHEN 'baca_retur_api74' THEN allowed:=ARRAY['kind','query']::text[];required:=allowed;nullable:=ARRAY[]::text[];types:='{"kind":"query","query":"raw"}'::jsonb;result_kind:='object';
 WHEN 'pratinjau_retur_api74' THEN allowed:=ARRAY['command']::text[];required:=allowed;nullable:=ARRAY[]::text[];types:='{"command":"raw"}'::jsonb;result_kind:='preview';
 WHEN 'simpan_retur_api74' THEN allowed:=ARRAY['command']::text[];required:=allowed;nullable:=ARRAY[]::text[];types:='{"command":"raw"}'::jsonb;result_kind:='object';
 WHEN 'status_retur_api74' THEN allowed:=ARRAY['command']::text[];required:=allowed;nullable:=ARRAY[]::text[];types:='{"command":"raw"}'::jsonb;result_kind:='object';
"""+a
assert s.count(a)==1;s=s.replace(a,b)
a=" WHEN 'pratinjau_retur47' THEN result:="
b=""" WHEN 'baca_retur_api74' THEN result:=lajur._baca_retur_api74(p_payload->>'kind',p_payload->'query');
 WHEN 'pratinjau_retur_api74' THEN result:=lajur._pratinjau_retur_api74(p_payload->'command');
 WHEN 'simpan_retur_api74' THEN result:=lajur._simpan_retur_api74(p_payload->'command');
 WHEN 'status_retur_api74' THEN result:=lajur._status_retur_api74(p_payload->'command');
"""+a
assert s.count(a)==1;s=s.replace(a,b)
c=dict(signature=r['signature'],old=r['body'],new=s,old_sha256=r['body_sha256'],semantic_attributes=r['semantic_attributes'],owner=r['owner'],language=r['language'],result=r['result'])
a,_,b=(W/'backend/migrations/0074_purchase_return_bridge.sql').read_text().split('$payload_return74$');b=b[:b.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')];a='-- Inactive typed preview through existing dispatcher; ACL unchanged.\n'+a[a.index('SET LOCAL ROLE'):]
p=W/'backend/migrations/0074_sales_return_entry.sql';p.write_text(a+'$payload_return74$'+json.dumps([c],ensure_ascii=False)+'$payload_return74$'+b)
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_DB_QA',functions=1,sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
