"""Factor only an exact pinned catalogue shape within the current snapshot.

One per-object metadata projection feeds the original scope-specific hashes.
No ready verdict, cross-request cache, DDL, role change or business-data read.
Unsupported SQL/parameters use the original query. Partial output fails closed.
"""
import hashlib,json,re
import asyncio
from weakref import WeakKeyDictionary,ref
from functools import lru_cache
from .health_catalogue import _key
SHAPE="WITH rels AS(SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur' AND c.relname IN(__RELATIONS__)),\n funcs AS(SELECT p.* FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur' AND p.proname IN(__FUNCTIONS__)),\n fks AS(SELECT c.* FROM pg_constraint c WHERE c.conrelid IN(SELECT oid FROM rels) AND c.contype='f'),\n metadata AS(SELECT jsonb_build_object(\n 'relations',(SELECT jsonb_agg(jsonb_build_object('name',r.relname,'kind',r.relkind,'owner',pg_get_userbyid(r.relowner),\n  'rls',r.relrowsecurity,'force',r.relforcerowsecurity,'options',r.reloptions,'view',CASE WHEN r.relkind='v' THEN pg_get_viewdef(r.oid) ELSE NULL END,\n  'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable) ORDER BY CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type)\n   FROM aclexplode(coalesce(r.relacl,acldefault('r',r.relowner)))a)) ORDER BY r.relname) FROM rels r),\n 'columns',(SELECT jsonb_agg(jsonb_build_array(r.relname,a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attisdropped,a.attidentity,a.attgenerated,pg_get_expr(d.adbin,d.adrelid),\n  CASE WHEN a.attcollation=0 THEN NULL ELSE(SELECT n.nspname||'.'||c.collname FROM pg_collation c JOIN pg_namespace n ON n.oid=c.collnamespace WHERE c.oid=a.attcollation) END,\n  (SELECT jsonb_agg(jsonb_build_array(CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x.grantee) END,x.privilege_type,x.is_grantable) ORDER BY x.grantee,x.privilege_type) FROM aclexplode(a.attacl)x)) ORDER BY r.relname,a.attnum)\n  FROM rels r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)),\n 'constraints',(SELECT jsonb_agg(jsonb_build_array(r.relname,c.conname,c.contype,c.condeferrable,c.condeferred,c.convalidated,c.conenforced,pg_get_constraintdef(c.oid,true)) ORDER BY r.relname,c.conname) FROM rels r JOIN pg_constraint c ON c.conrelid=r.oid),\n 'indexes',(SELECT jsonb_agg(jsonb_build_array(r.relname,i.indisunique,i.indisprimary,i.indisvalid,i.indisready,pg_get_indexdef(i.indexrelid)) ORDER BY r.relname,pg_get_indexdef(i.indexrelid)) FROM rels r JOIN pg_index i ON i.indrelid=r.oid),\n 'policies',(SELECT jsonb_agg(jsonb_build_array(r.relname,p.polname,p.polcmd,p.polpermissive,\n  (SELECT jsonb_agg(CASE WHEN x=0 THEN 'PUBLIC' ELSE pg_get_userbyid(x) END ORDER BY x) FROM unnest(p.polroles)x),pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid)) ORDER BY r.relname,p.polname) FROM rels r JOIN pg_policy p ON p.polrelid=r.oid),\n 'triggers',(SELECT jsonb_agg(v ORDER BY v::text) FROM(SELECT jsonb_build_object('table',n.nspname||'.'||r.relname,'name',CASE WHEN t.tgisinternal THEN NULL ELSE t.tgname END,\n  'function',(SELECT ns.nspname||'.'||p.proname||'('||oidvectortypes(p.proargtypes)||')' FROM pg_proc p JOIN pg_namespace ns ON ns.oid=p.pronamespace WHERE p.oid=t.tgfoid),\n  'type',t.tgtype,'enabled',t.tgenabled,'internal',t.tgisinternal,'deferrable',t.tgdeferrable,'deferred',t.tginitdeferred,'attrs',t.tgattr::text,'args',encode(t.tgargs,'hex'),\n  'constraint',c.conname,'definition',CASE WHEN t.tgisinternal THEN NULL ELSE pg_get_triggerdef(t.oid,true) END) v\n  FROM pg_trigger t JOIN pg_class r ON r.oid=t.tgrelid JOIN pg_namespace n ON n.oid=r.relnamespace LEFT JOIN pg_constraint c ON c.oid=t.tgconstraint\n  WHERE t.tgrelid IN(SELECT oid FROM rels) OR t.tgconstraint IN(SELECT oid FROM fks))x),\n 'functions',(SELECT jsonb_agg(jsonb_build_object('name',p.proname,'args',oidvectortypes(p.proargtypes),'arguments',pg_get_function_arguments(p.oid),'cost',p.procost,'rows',p.prorows,'return',format_type(p.prorettype,NULL),\n  'owner',pg_get_userbyid(p.proowner),'language',(SELECT lanname FROM pg_language WHERE oid=p.prolang),'definer',p.prosecdef,'volatility',p.provolatile,'strict',p.proisstrict,'parallel',p.proparallel,'leakproof',p.proleakproof,'returns_set',p.proretset,\n  'config',p.proconfig,'body',md5(p.prosrc),'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type,a.is_grantable) ORDER BY CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type)\n   FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a)) ORDER BY p.proname,oidvectortypes(p.proargtypes)) FROM funcs p)) AS body)\nSELECT encode(sha256(convert_to(body::text,'UTF8')),'hex') FROM metadata"
# Preserve the original text ordering once across overlapping scopes; sort
# scope subsets by this ordinal without repeatedly serializing trigger JSON.
# Serialize each public metadata element once; preserve canonical JSONB layout.
LAYOUT_MATCH='jsonb_build_object(\'columns\',NULL,\'indexes\',NULL,\'policies\',NULL,\'triggers\',NULL,\'functions\',NULL,\'relations\',NULL,\'constraints\',NULL)::text=\'{"columns": null, "indexes": null, "policies": null, "triggers": null, "functions": null, "relations": null, "constraints": null}\' AND jsonb_build_array(NULL,NULL)::text=\'[null, null]\' AND jsonb_build_array(NULL)::text=\'[null]\' AND jsonb_build_array()::text=\'[]\''
QUERY='WITH scope_inputs AS MATERIALIZED(\n SELECT key,ARRAY(SELECT jsonb_array_elements_text(relations))AS relations,\n ARRAY(SELECT jsonb_array_elements_text(functions))AS functions\n FROM jsonb_to_recordset(%s::jsonb)AS s(key text,relations jsonb,functions jsonb) LIMIT 32),\n rels AS MATERIALIZED(SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace\n WHERE n.nspname=\'lajur\'AND c.relname IN(SELECT unnest(relations)FROM scope_inputs)),\n funcs AS MATERIALIZED(SELECT p.* FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace\n WHERE n.nspname=\'lajur\'AND p.proname IN(SELECT unnest(functions)FROM scope_inputs)),\n relation_meta AS MATERIALIZED(SELECT r.relname AS name,jsonb_build_object(\'name\',r.relname,\'kind\',r.relkind,\'owner\',pg_get_userbyid(r.relowner),\n \'rls\',r.relrowsecurity,\'force\',r.relforcerowsecurity,\'options\',r.reloptions,\'view\',CASE WHEN r.relkind=\'v\' THEN pg_get_viewdef(r.oid) ELSE NULL END,\n \'acl\',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN \'PUBLIC\' ELSE pg_get_userbyid(a.grantee) END,pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)\n ORDER BY CASE WHEN a.grantee=0 THEN \'PUBLIC\' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type)FROM aclexplode(coalesce(r.relacl,acldefault(\'r\',r.relowner)))a))AS v FROM rels r),\n column_meta AS MATERIALIZED(SELECT r.relname AS name,a.attnum,jsonb_build_array(r.relname,a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attisdropped,a.attidentity,a.attgenerated,pg_get_expr(d.adbin,d.adrelid),\n CASE WHEN a.attcollation=0 THEN NULL ELSE(SELECT n.nspname||\'.\'||c.collname FROM pg_collation c JOIN pg_namespace n ON n.oid=c.collnamespace WHERE c.oid=a.attcollation) END,\n (SELECT jsonb_agg(jsonb_build_array(CASE WHEN x.grantee=0 THEN \'PUBLIC\' ELSE pg_get_userbyid(x.grantee) END,x.privilege_type,x.is_grantable)ORDER BY x.grantee,x.privilege_type)FROM aclexplode(a.attacl)x))AS v\n FROM rels r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)),\n constraint_meta AS MATERIALIZED(SELECT r.relname AS name,c.conname,jsonb_build_array(r.relname,c.conname,c.contype,c.condeferrable,c.condeferred,c.convalidated,c.conenforced,pg_get_constraintdef(c.oid,true))AS v\n FROM rels r JOIN pg_constraint c ON c.conrelid=r.oid),\n index_rows AS MATERIALIZED(SELECT r.relname AS name,i.indisunique,i.indisprimary,i.indisvalid,i.indisready,pg_get_indexdef(i.indexrelid)AS definition FROM rels r JOIN pg_index i ON i.indrelid=r.oid),\n index_meta AS MATERIALIZED(SELECT name,definition,jsonb_build_array(name,indisunique,indisprimary,indisvalid,indisready,definition)AS v FROM index_rows),\n policy_meta AS MATERIALIZED(SELECT r.relname AS name,p.polname,jsonb_build_array(r.relname,p.polname,p.polcmd,p.polpermissive,\n (SELECT jsonb_agg(CASE WHEN x=0 THEN \'PUBLIC\' ELSE pg_get_userbyid(x) END ORDER BY x)FROM unnest(p.polroles)x),pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid))AS v\n FROM rels r JOIN pg_policy p ON p.polrelid=r.oid),\n fk_members AS MATERIALIZED(SELECT c.oid,r.relname AS name FROM pg_constraint c JOIN rels r ON r.oid=c.conrelid WHERE c.contype=\'f\'),\n trigger_meta AS MATERIALIZED(SELECT r.oid AS relid,r.relname AS name,t.tgconstraint,jsonb_build_object(\'table\',n.nspname||\'.\'||r.relname,\'name\',CASE WHEN t.tgisinternal THEN NULL ELSE t.tgname END,\n \'function\',(SELECT ns.nspname||\'.\'||p.proname||\'(\'||oidvectortypes(p.proargtypes)||\')\'FROM pg_proc p JOIN pg_namespace ns ON ns.oid=p.pronamespace WHERE p.oid=t.tgfoid),\n \'type\',t.tgtype,\'enabled\',t.tgenabled,\'internal\',t.tgisinternal,\'deferrable\',t.tgdeferrable,\'deferred\',t.tginitdeferred,\'attrs\',t.tgattr::text,\'args\',encode(t.tgargs,\'hex\'),\n \'constraint\',c.conname,\'definition\',CASE WHEN t.tgisinternal THEN NULL ELSE pg_get_triggerdef(t.oid,true) END)AS v\n FROM pg_trigger t JOIN pg_class r ON r.oid=t.tgrelid JOIN pg_namespace n ON n.oid=r.relnamespace LEFT JOIN pg_constraint c ON c.oid=t.tgconstraint\n WHERE t.tgrelid IN(SELECT oid FROM rels)OR t.tgconstraint IN(SELECT oid FROM fk_members)),\n trigger_order AS MATERIALIZED(SELECT relid,tgconstraint,v,row_number()OVER(ORDER BY v::text)AS ordinal FROM trigger_meta),\n function_rows AS MATERIALIZED(SELECT p.*,oidvectortypes(p.proargtypes)AS signature FROM funcs p),\n function_meta AS MATERIALIZED(SELECT p.proname AS name,p.signature,jsonb_build_object(\'name\',p.proname,\'args\',p.signature,\'arguments\',pg_get_function_arguments(p.oid),\'cost\',p.procost,\'rows\',p.prorows,\'return\',format_type(p.prorettype,NULL),\n \'owner\',pg_get_userbyid(p.proowner),\'language\',(SELECT lanname FROM pg_language WHERE oid=p.prolang),\'definer\',p.prosecdef,\'volatility\',p.provolatile,\'strict\',p.proisstrict,\'parallel\',p.proparallel,\'leakproof\',p.proleakproof,\'returns_set\',p.proretset,\n \'config\',p.proconfig,\'body\',md5(p.prosrc),\'acl\',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN \'PUBLIC\' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type,a.is_grantable)\n ORDER BY CASE WHEN a.grantee=0 THEN \'PUBLIC\' ELSE pg_get_userbyid(a.grantee) END,a.privilege_type)FROM aclexplode(coalesce(p.proacl,acldefault(\'f\',p.proowner)))a))AS v FROM function_rows p),\n format_layout AS MATERIALIZED(SELECT (jsonb_build_object(\'columns\',NULL,\'indexes\',NULL,\'policies\',NULL,\'triggers\',NULL,\'functions\',NULL,\'relations\',NULL,\'constraints\',NULL)::text=\'{"columns": null, "indexes": null, "policies": null, "triggers": null, "functions": null, "relations": null, "constraints": null}\' AND jsonb_build_array(NULL,NULL)::text=\'[null, null]\' AND jsonb_build_array(NULL)::text=\'[null]\' AND jsonb_build_array()::text=\'[]\')AS matches),\n columns_text AS MATERIALIZED(SELECT name,attnum,v::text AS txt FROM column_meta),\n indexes_text AS MATERIALIZED(SELECT name,definition,v::text AS txt FROM index_meta),\n policies_text AS MATERIALIZED(SELECT name,polname,v::text AS txt FROM policy_meta),\n triggers_text AS MATERIALIZED(SELECT relid,tgconstraint,ordinal,v::text AS txt FROM trigger_order),\n functions_text AS MATERIALIZED(SELECT name,signature,v::text AS txt FROM function_meta),\n relations_text AS MATERIALIZED(SELECT name,v::text AS txt FROM relation_meta),\n constraints_text AS MATERIALIZED(SELECT name,conname,v::text AS txt FROM constraint_meta),\n metadata AS(SELECT s.key,CASE WHEN(SELECT matches FROM format_layout)THEN concat(\'{"columns": \',(SELECT coalesce(\'[\'||string_agg(txt,\', \' ORDER BY name,attnum)||\']\',\'null\')FROM columns_text WHERE name=ANY(s.relations)),\', "indexes": \',(SELECT coalesce(\'[\'||string_agg(txt,\', \' ORDER BY name,definition)||\']\',\'null\')FROM indexes_text WHERE name=ANY(s.relations)),\', "policies": \',(SELECT coalesce(\'[\'||string_agg(txt,\', \' ORDER BY name,polname)||\']\',\'null\')FROM policies_text WHERE name=ANY(s.relations)),\', "triggers": \',(SELECT coalesce(\'[\'||string_agg(txt,\', \' ORDER BY ordinal)||\']\',\'null\')FROM triggers_text WHERE relid IN(SELECT oid FROM rels WHERE relname=ANY(s.relations))OR tgconstraint IN(SELECT oid FROM fk_members WHERE name=ANY(s.relations))),\', "functions": \',(SELECT coalesce(\'[\'||string_agg(txt,\', \' ORDER BY name,signature)||\']\',\'null\')FROM functions_text WHERE name=ANY(s.functions)),\', "relations": \',(SELECT coalesce(\'[\'||string_agg(txt,\', \' ORDER BY name)||\']\',\'null\')FROM relations_text WHERE name=ANY(s.relations)),\', "constraints": \',(SELECT coalesce(\'[\'||string_agg(txt,\', \' ORDER BY name,conname)||\']\',\'null\')FROM constraints_text WHERE name=ANY(s.relations)),\'}\')ELSE jsonb_build_object(\n \'relations\',(SELECT jsonb_agg(v ORDER BY name)FROM relation_meta WHERE name=ANY(s.relations)),\n \'columns\',(SELECT jsonb_agg(v ORDER BY name,attnum)FROM column_meta WHERE name=ANY(s.relations)),\n \'constraints\',(SELECT jsonb_agg(v ORDER BY name,conname)FROM constraint_meta WHERE name=ANY(s.relations)),\n \'indexes\',(SELECT jsonb_agg(v ORDER BY name,definition)FROM index_meta WHERE name=ANY(s.relations)),\n \'policies\',(SELECT jsonb_agg(v ORDER BY name,polname)FROM policy_meta WHERE name=ANY(s.relations)),\n \'triggers\',(SELECT jsonb_agg(v ORDER BY ordinal)FROM trigger_order WHERE relid IN(SELECT oid FROM rels WHERE relname=ANY(s.relations))OR tgconstraint IN(SELECT oid FROM fk_members WHERE name=ANY(s.relations))),\n \'functions\',(SELECT jsonb_agg(v ORDER BY name,signature)FROM function_meta WHERE name=ANY(s.functions)))::text END AS body FROM scope_inputs s)\n SELECT key,encode(sha256(convert_to(body::text,\'UTF8\')),\'hex\')FROM metadata ORDER BY key'
def _scope(query):
 if not isinstance(query,str):return None
 r=re.search(r'c\.relname IN\(([^)]*)\)',query)
 f=re.search(r'p\.proname IN\(([^)]*)\)',query)
 if not r or not f:return None
 def names(value):
  if not re.fullmatch(r"'[a-z0-9_]+'(?:,'[a-z0-9_]+')*",value):return None
  return tuple(x[1:-1]for x in value.split(','))
 relations,functions=names(r[1]),names(f[1])
 if not relations or not functions:return None
 shape=re.sub(r'c\.relname IN\([^)]*\)','c.relname IN(__RELATIONS__)',query,count=1)
 shape=re.sub(r'p\.proname IN\([^)]*\)','p.proname IN(__FUNCTIONS__)',shape,count=1)
 if shape!=SHAPE:return None
 return dict(key=hashlib.sha256(query.encode()).hexdigest(),relations=relations,functions=functions)
@lru_cache(maxsize=4)
def spec(keys):
 selected={}
 inputs=[]
 for key in keys:
  query,params=key
  scope=_scope(query)if params=='null'else None
  if scope is not None:
   selected[scope['key']]=key;inputs.append(scope)
 if not 2<=len(inputs)<=32:return None
 return selected,(json.dumps(inputs,separators=(',',':')),)
def request(catalogue,key):
 # Gate discovery already proved the current76 footprint on this same snapshot.
 # Older schemas retain their original one-query-at-a-time behavior.
 from . import next110_startup
 if catalogue.rows.get(_key(next110_startup.FOOTPRINT,None))!=(True,):return None
 result=spec(tuple(sorted(catalogue.allowed)))
 if result is None or key not in result[0].values():return None
 return result
def decoded(selected,rows):
 if len(rows)!=len(selected):raise ValueError('Hasil pemeriksaan metadata tidak lengkap.')
 result={}
 for row in rows:
  if type(row)is not tuple or len(row)!=2 or row[0]not in selected or selected[row[0]]in result or type(row[1])is not str or not re.fullmatch('[0-9a-f]{64}',row[1]):
   raise ValueError('Hasil pemeriksaan metadata tidak sah.')
  result[selected[row[0]]]=(row[1],)
 return result
def fill(catalogue,key):
 item=request(catalogue,key)
 if item is None:return
 selected,params=item
 from . import catalogue_epoch120 as reuse
 stamp,cached=reuse.lookup(catalogue,selected.values())
 if cached is not None:
  catalogue.rows.update(cached);return
 rows=catalogue.connection.execute(QUERY,params).fetchall()
 result=decoded(selected,rows)
 reuse.publish(catalogue,stamp,result)
 catalogue.rows.update(result)
# Only in-flight worker projections are queued; no metadata verdict is retained.
_ASYNC_LOCKS=WeakKeyDictionary()
def _async_projection_lock():
 loop=asyncio.get_running_loop()
 item=_ASYNC_LOCKS.get(loop)
 lock=item()if item is not None else None
 if lock is None:
  lock=asyncio.Lock();_ASYNC_LOCKS[loop]=ref(lock)
 return lock
async def async_fill(catalogue,key):
 item=request(catalogue,key)
 if item is None:return
 layout=getattr(catalogue,'_fast_layout_ok',None)
 if layout is None:
  layout=await(await catalogue.connection.execute('SELECT '+LAYOUT_MATCH)).fetchone()==(True,)
  catalogue._fast_layout_ok=layout
 if not layout:return
 selected,params=item
 async with _async_projection_lock():
  from . import catalogue_epoch120 as reuse
  stamp,cached=await reuse.async_lookup(catalogue,selected.values())
  if cached is not None:
   catalogue.rows.update(cached);return
  rows=await(await catalogue.connection.execute(QUERY,params)).fetchall()
  result=decoded(selected,rows)
  await reuse.async_publish(catalogue,stamp,result)
 catalogue.rows.update(result)
