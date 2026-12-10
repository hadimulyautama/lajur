-- Extend the existing nonce/identity families; no new nonce table or weakened
-- early-XID/advisory-lock guard. Every source pin is exact financial71.
SET LOCAL ROLE lajur_pilot_owner;
DO $nonce72$DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;anchor text;replacement text;expr text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p
 WHERE oid=to_regprocedure('lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'abf04b2e0df0e2e0f3f84c90636df0f8f6f09f47a14fad4102fda0b17e1c05d9'THEN RAISE EXCEPTION 'Exact71 shared nonce source required';END IF;
 anchor:=$a$'supplier_money71','supplier_money71_cancel')$a$;
 replacement:=$r$'supplier_money71','supplier_money71_cancel','conversion_lot72','conversion_lot72_cancel')$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Shared nonce72 anchor changed';END IF;
 EXECUTE replace(definition,src,replace(src,anchor,replacement));
 SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid)');
 IF after_attrs IS DISTINCT FROM attrs THEN RAISE EXCEPTION 'Shared nonce72 attributes changed';END IF;
 SELECT pg_get_expr(conbin,conrelid)INTO STRICT expr FROM pg_constraint WHERE conrelid='lajur.request_aset_kandidat'::regclass AND conname='request_aset_kandidat_jalur_check';
 IF expr NOT LIKE'%supplier_money71_cancel%'OR expr LIKE'%conversion_lot72%'THEN RAISE EXCEPTION 'Exact71 shared nonce constraint required';END IF;
 ALTER TABLE lajur.request_aset_kandidat DROP CONSTRAINT request_aset_kandidat_jalur_check;
 EXECUTE 'ALTER TABLE lajur.request_aset_kandidat ADD CONSTRAINT request_aset_kandidat_jalur_check CHECK(('||expr||')OR jalur IN(''conversion_lot72'',''conversion_lot72_cancel''))';
END $nonce72$;

DO $identity72$DECLARE sig text;before_hash text;anchor text;replacement text;src text;definition text;attrs jsonb;after_attrs jsonb;BEGIN
 FOR sig,before_hash,anchor,replacement IN VALUES
 ('lajur.cek_identitas_stok26(uuid,uuid[],boolean)','d485d693d6e76a5d4af85921cd6f811b6b00313d16e2d75451279a5ea2b3681f',
 $a$   UNION ALL SELECT id FROM lajur.alokasi_bayar_pemasok71 WHERE perusahaan_id=p_t$a$,
 $r$   UNION ALL SELECT id FROM lajur.alokasi_bayar_pemasok71 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.kebijakan_lot72 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.peristiwa_lot72 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.lot_fisik72 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.dokumen_konversi_lot72 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.versi_konversi_lot72 WHERE perusahaan_id=p_t$r$),
 ('lajur.cek_kunci_transfer(uuid,uuid[])','58b1cc80b77e95f6f7a2ecb7345502e24ce9a36cbfe1daaafcd96db2585387cf',
 $a$ IF EXISTS(SELECT FROM lajur.versi_uang_pemasok71$a$,
 $r$ IF EXISTS(SELECT FROM lajur.versi_konversi_lot72 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.peristiwa_lot72 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.versi_uang_pemasok71$r$)
 LOOP
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p WHERE oid=to_regprocedure(sig);
  IF encode(sha256(convert_to(src,'UTF8')),'hex')<>before_hash OR(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN
   RAISE EXCEPTION 'Exact71 identity source required: %',sig;END IF;
  EXECUTE replace(definition,src,replace(src,anchor,replacement));
  SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure(sig);
  IF after_attrs IS DISTINCT FROM attrs THEN RAISE EXCEPTION 'Identity72 attributes changed: %',sig;END IF;
 END LOOP;
END $identity72$;
