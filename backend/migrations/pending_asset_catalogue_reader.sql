-- PRIVATE code/schema metadata only; never business rows or identity secrets.
-- A controlled reference installation supplies expected metadata. Production
-- observations, heartbeat, a GUC or a client-supplied digest are not authority.
CREATE FUNCTION lajur._metadata_penyesuaian108(p_objects text[] DEFAULT NULL)RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 WITH functions AS(
 SELECT 'function:'||format('%I.%I(%s)',n.nspname,p.proname,(SELECT string_agg(format_type(x,NULL),','ORDER BY ord)FROM unnest(p.proargtypes::oid[])WITH ORDINALITY a(x,ord)))name,
 jsonb_build_object('owner',pg_get_userbyid(p.proowner),'language',l.lanname,'returns',format_type(p.prorettype,NULL),'kind',p.prokind,'set',p.proretset,
 'volatility',p.provolatile,'definer',p.prosecdef,'strict',p.proisstrict,'parallel',p.proparallel,'leakproof',p.proleakproof,'config',p.proconfig,
 'argmodes',p.proargmodes,'argnames',p.proargnames,'defaults',pg_get_expr(p.proargdefaults,0),
 'source',encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'),
 'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)ORDER BY CASE WHEN a.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a))data
 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang WHERE n.nspname='lajur'
 ), relations AS(
 SELECT 'relation:'||format('%I.%I',n.nspname,c.relname)name,
 jsonb_build_object('owner',pg_get_userbyid(c.relowner),'kind',c.relkind,'rls',c.relrowsecurity,'force_rls',c.relforcerowsecurity,'options',c.reloptions,
 'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)ORDER BY CASE WHEN a.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)FROM aclexplode(coalesce(c.relacl,acldefault('r',c.relowner)))a),
 'columns',(SELECT jsonb_agg(jsonb_build_array(a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attidentity,a.attgenerated,pg_get_expr(d.adbin,d.adrelid),a.attacl)ORDER BY a.attnum)
   FROM pg_attribute a LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped),
 'constraints',(SELECT jsonb_agg(jsonb_build_array(k.conname,k.contype,k.condeferrable,k.condeferred,k.convalidated,pg_get_constraintdef(k.oid))ORDER BY k.conname)FROM pg_constraint k WHERE k.conrelid=c.oid),
 'indexes',(SELECT jsonb_agg(jsonb_build_array(pg_get_indexdef(i.indexrelid),i.indisvalid,i.indisready,i.indislive)ORDER BY pg_get_indexdef(i.indexrelid))FROM pg_index i WHERE i.indrelid=c.oid),
 'triggers',(SELECT jsonb_agg(jsonb_build_array(t.tgname,t.tgenabled,pg_get_triggerdef(t.oid))ORDER BY t.tgname)FROM pg_trigger t WHERE t.tgrelid=c.oid AND NOT t.tgisinternal),
 'internal_triggers',(SELECT jsonb_agg(x.data ORDER BY x.data::text)FROM(SELECT jsonb_build_array(t.tgenabled,t.tgtype,t.tgdeferrable,t.tginitdeferred,t.tgfoid::regproc::text)data FROM pg_trigger t WHERE t.tgrelid=c.oid AND t.tgisinternal)x),
 'policies',(SELECT jsonb_agg(jsonb_build_array(p.polname,p.polcmd,p.polpermissive,(SELECT jsonb_agg(CASE WHEN role_id=0 THEN'PUBLIC'ELSE pg_get_userbyid(role_id)END ORDER BY CASE WHEN role_id=0 THEN'PUBLIC'ELSE pg_get_userbyid(role_id)END)FROM unnest(p.polroles)role_id),pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid))ORDER BY p.polname)FROM pg_policy p WHERE p.polrelid=c.oid),
 'view',CASE WHEN c.relkind IN('v','m')THEN pg_get_viewdef(c.oid)END)data
 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relkind IN('r','p','v','m')
 ), all_objects AS(SELECT *FROM functions UNION ALL SELECT *FROM relations)
 SELECT coalesce(jsonb_object_agg(name,data ORDER BY name),'{}'::jsonb)FROM all_objects WHERE p_objects IS NULL OR name=ANY(p_objects)
$$;
REVOKE ALL ON FUNCTION lajur._metadata_penyesuaian108(text[])FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
