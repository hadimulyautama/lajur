-- Proposed reviewed-composition successor460. Installer/admission controlled.
-- Exactly one metadata function body changes; all guards, OID/owner/ACL/ABI,
-- other source pins, accounting rows and financial writers remain intact.
-- No dynamic acceptance of arbitrary current metadata. Targets are fixed below.
-- Use only through the official admitted operator in one owned transaction,
-- with exclusive canonical lifecycle and writer/worker quiescence verified.
DO $composition460$
DECLARE f oid; attrs jsonb; after_attrs jsonb; body text; definition text;
 expected jsonb:='{"_shared":"b427d2cb01de1a448c3b1cc5e667b3dc67b162d95fcad58864c9e59daab38017","conversion":"8bb59c143e7bceacb967f071f5663200a1809d5ae6f949f705b2de1494cc193e","opening":"bcd02b05df85782458411b87db0ea4482e17e790598f3a6e79a09c2800e5f692","purchase":"100276371a7660d4d19bb88818b094641b99c703fecb689a808faaa0be0b4668","purchase_return":"6d05e5c020eb4778e5fcec937b07bb9a90d3b40b3e0c88bf8919ebb5f315b028","receiving":"111ed7efbc72ab7d4d6f1e8a6c36f7cfda4057e9d15a9118aee7104d6bb5055a","sale":"5b1363dc832705b8feaaa536d057475683001e5ff79920712851f3b87a1ff216","sales_return":"d4077a4bfb76602fee8be3c9f5e0669624352cb957fc4649df25da1ea2336400","shipment":"9f4d75582029d9bf94977ae8a56397c1c192401ecdb4d964cb0e200846ee9a20","transfer":"695d3fc5ec8f95f63838a1a47882cc0475ef2d3042db13f4938ae6185a5eb01a"}'::jsonb;
 target jsonb:='{"_shared":"b427d2cb01de1a448c3b1cc5e667b3dc67b162d95fcad58864c9e59daab38017","conversion":"8bb59c143e7bceacb967f071f5663200a1809d5ae6f949f705b2de1494cc193e","opening":"bcd02b05df85782458411b87db0ea4482e17e790598f3a6e79a09c2800e5f692","purchase":"36d0275bde06b8449a47224b5ef87ea181d501f50a73c87276f9dd2a57d81c17","purchase_return":"5c936f0da63b2ce3713b07295eeee6363bc3ff4b9a36e96528f329d7283bc907","receiving":"111ed7efbc72ab7d4d6f1e8a6c36f7cfda4057e9d15a9118aee7104d6bb5055a","sale":"5b1363dc832705b8feaaa536d057475683001e5ff79920712851f3b87a1ff216","sales_return":"d4077a4bfb76602fee8be3c9f5e0669624352cb957fc4649df25da1ea2336400","shipment":"9f4d75582029d9bf94977ae8a56397c1c192401ecdb4d964cb0e200846ee9a20","transfer":"695d3fc5ec8f95f63838a1a47882cc0475ef2d3042db13f4938ae6185a5eb01a"}'::jsonb;
 body_hash text; g record; done boolean:=false;
BEGIN
 PERFORM pg_advisory_xact_lock(714602983771);
 f:=to_regprocedure('lajur._pin_instalasi_lot72()');
 IF f IS NULL THEN RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Exact lot pin function required';END IF;
 SELECT to_jsonb(p)-'prosrc',p.prosrc,pg_get_functiondef(p.oid),
  encode(sha256(convert_to(p.prosrc,'UTF8')),'hex')
 INTO STRICT attrs,body,definition,body_hash FROM pg_proc p WHERE p.oid=f;
 IF pg_get_userbyid((attrs->>'proowner')::oid)<>'lajur_pilot_owner'
 OR (attrs->>'prokind') IS DISTINCT FROM 'f' OR (attrs->>'prorettype') IS DISTINCT FROM '3802'
 OR (attrs->>'prosecdef') IS DISTINCT FROM 'false' OR (attrs->>'provolatile') IS DISTINCT FROM 'i'
 OR attrs->'proconfig' IS DISTINCT FROM '["search_path=pg_catalog"]'::jsonb
 OR EXISTS(SELECT FROM aclexplode(coalesce((SELECT proacl FROM pg_proc WHERE oid=f),acldefault('f',(attrs->>'proowner')::oid)))a WHERE a.grantee<>(attrs->>'proowner')::oid)
 THEN RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Lot pin function ownership or permissions changed';END IF;
 IF body_hash='ccd039e31e63693fb4deef9a68cdefab5122d411e0a819481f8951c6e886b651' AND lajur._pin_instalasi_lot72()=target THEN
  done:=true;
 ELSIF body_hash<>'ca5dd4e1431bf82935bc07fab376a707ead5c7fac4781bb9a684621619718938' OR lajur._pin_instalasi_lot72()<>expected THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Unreviewed predecessor lot pin source';
 END IF;
 FOR g IN SELECT * FROM(VALUES
 ('lajur._jaga_alur_pembelian77()','73e3127e67e2652fd751533623edcf1d993f332477953be5ef3e1e80751f4d47'),
 ('lajur._jaga_koreksi_stok_dp_langsung77()','1634089ce81c7168e1ab8bc27a3f166a316740b829e4acf9e723619ccffb6fcb')
 )v(signature,body_sha) LOOP
  IF NOT EXISTS(SELECT FROM pg_proc p WHERE p.oid=to_regprocedure(g.signature)
   AND encode(sha256(convert_to(p.prosrc,'UTF8')),'hex')=g.body_sha
   AND pg_get_userbyid(p.proowner)='lajur_pilot_owner'
   AND p.proconfig=ARRAY['search_path=pg_catalog']::text[]
   AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE a.grantee<>p.proowner))
  THEN RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Reviewed purchasing enforcement guard unavailable';END IF;
 END LOOP;
 -- The full current pin includes both new enforcement guards and legacy sources.
 IF lajur._pin_sumber_lot72('purchase') IS DISTINCT FROM '36d0275bde06b8449a47224b5ef87ea181d501f50a73c87276f9dd2a57d81c17' THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Unreviewed purchase source composition';
 END IF;
 -- CP459 proves the pre77 return hash is recovered exactly when only the
 -- two reviewed guards AND their constraint-trigger metadata are projected out.
 -- Runtime accepts only the fixed complete successor, never arbitrary resealing.
 IF lajur._pin_sumber_lot72('purchase_return') IS DISTINCT FROM '5c936f0da63b2ce3713b07295eeee6363bc3ff4b9a36e96528f329d7283bc907' THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Unreviewed purchase-return source composition';
 END IF;
 PERFORM lajur._kontrak_lot72();
 IF NOT done THEN
  IF(length(body)-length(replace(body,'100276371a7660d4d19bb88818b094641b99c703fecb689a808faaa0be0b4668','')))/length('100276371a7660d4d19bb88818b094641b99c703fecb689a808faaa0be0b4668')<>1 THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Lot pin source anchor changed';
  END IF;
  body:=replace(body,'100276371a7660d4d19bb88818b094641b99c703fecb689a808faaa0be0b4668','36d0275bde06b8449a47224b5ef87ea181d501f50a73c87276f9dd2a57d81c17');
  IF(length(body)-length(replace(body,'6d05e5c020eb4778e5fcec937b07bb9a90d3b40b3e0c88bf8919ebb5f315b028','')))/length('6d05e5c020eb4778e5fcec937b07bb9a90d3b40b3e0c88bf8919ebb5f315b028')<>1 THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Return pin source anchor changed';
  END IF;
  body:=replace(body,'6d05e5c020eb4778e5fcec937b07bb9a90d3b40b3e0c88bf8919ebb5f315b028','5c936f0da63b2ce3713b07295eeee6363bc3ff4b9a36e96528f329d7283bc907');
  IF encode(sha256(convert_to(body,'UTF8')),'hex')<>'ccd039e31e63693fb4deef9a68cdefab5122d411e0a819481f8951c6e886b651' THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Unexpected target lot pin body';
  END IF;
  IF(length(definition)-length(replace(definition,(SELECT prosrc FROM pg_proc WHERE oid=f),'')))/length((SELECT prosrc FROM pg_proc WHERE oid=f))<>1 THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Lot pin definition anchor changed';
  END IF;
  EXECUTE replace(definition,(SELECT prosrc FROM pg_proc WHERE oid=f),body);
 END IF;
 SELECT to_jsonb(p)-'prosrc' INTO STRICT after_attrs FROM pg_proc p WHERE p.oid=f;
 IF after_attrs IS DISTINCT FROM attrs OR lajur._pin_instalasi_lot72() IS DISTINCT FROM target THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Lot pin ABI/ACL/other modules changed';
 END IF;
 PERFORM lajur._cek_pin_sumber_lot72('purchase',lajur._pin_instalasi_lot72());
 PERFORM lajur._cek_pin_sumber_lot72('purchase_return',lajur._pin_instalasi_lot72());
 PERFORM lajur._kontrak_lot72();
END $composition460$;
