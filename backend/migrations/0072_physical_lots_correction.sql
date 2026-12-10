-- Narrow canonical33 compatibility: a genuine lot/operational attribution
-- correction can change physical input while all book arguments stay equal.
-- It still uses canonical inverse+replacement, period, lock and costing guards.
-- No fake reference, second journal writer or caller-supplied override flag.
SET LOCAL ROLE lajur_pilot_owner;

-- Equality of monetary/quantity balances is numeric, not formatting-sensitive.
-- A fractional inverse can turn sum(numeric)::text from "1" into "1.00".
-- Keep every amount, source, account and policy; normalize only the two
-- already-canonical numeric STRING fields within the balance comparison.
CREATE FUNCTION lajur._saldo_dampak_konversi_lot72(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE result jsonb;k text;v numeric;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo pembanding konversi tidak sesuai';END IF;
 result:=p-ARRAY['kejadian','ordinal','terakhir'];
 FOREACH k IN ARRAY ARRAY['jumlah','nilai']LOOP
  IF jsonb_typeof(result->k)='string'THEN
   v:=(result->>k)::numeric;
   IF v IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo pembanding konversi harus terhingga';END IF;
   result:=jsonb_set(result,ARRAY[k],to_jsonb(trim_scale(v)::text));
  END IF;
 END LOOP;
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION lajur._saldo_dampak_konversi_lot72(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
DO $balance_comparison33$DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;changed text;a text;b text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p
 WHERE oid=to_regprocedure('lajur._dampak_konversi33(jsonb)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'657467fbfa9a9d43ce6f05964890d82d303c30db6abd602d69d6a9b0831d186c'
 OR(attrs->>'prosecdef')::boolean IS DISTINCT FROM false OR attrs->>'provolatile'<>'i'
 OR attrs->'proconfig'IS DISTINCT FROM'["search_path=pg_catalog"]'::jsonb THEN RAISE EXCEPTION 'Exact canonical33 balance comparison required';END IF;
 a:=$a$(value->'saldo')-ARRAY['kejadian','ordinal','terakhir']$a$;
 b:=$b$(p->'hasil'->'saldo')-ARRAY['kejadian','ordinal','terakhir']$b$;
 IF(length(src)-length(replace(src,a,'')))/length(a)<>1 OR(length(src)-length(replace(src,b,'')))/length(b)<>1 THEN RAISE EXCEPTION 'Exact canonical33 balance paths required';END IF;
 changed:=replace(replace(src,a,'lajur._saldo_dampak_konversi_lot72(value->''saldo'')'),b,'lajur._saldo_dampak_konversi_lot72(p->''hasil''->''saldo'')');
 EXECUTE replace(definition,src,changed);
 SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._dampak_konversi33(jsonb)');
 IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Canonical33 comparison attributes changed';END IF;
END $balance_comparison33$;

CREATE FUNCTION lajur._perubahan_fisik_konversi_lot72(p_id uuid,p_asal uuid,p_input jsonb)RETURNS boolean
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_konversi_lot72%ROWTYPE;old lajur.versi_konversi_lot72%ROWTYPE;mapped jsonb;new_lots jsonb;old_lots jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT *INTO v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,inverse_id,aksi)=(t,p_id,'update');
 IF NOT FOUND THEN RETURN false;END IF;
 SELECT *INTO STRICT old FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,id)=(t,v.asal_id);
 IF(old.canonical_id,v.tanggal,v.pengguna_id,v.prinsipal,v.prinsipal_oid,v.inverse_id)IS DISTINCT FROM
 (p_asal,old.tanggal,a,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user),lajur._id_adaptor_lot72(v.id,'correction'))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konteks koreksi fisik tidak cocok dengan dokumen';END IF;
 mapped:=lajur._isian_konversi_lot72(v.payload->'input')-ARRAY['gudang','tanggal','produk','revisi'];
 IF mapped IS DISTINCT FROM p_input OR NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id,r.jalur,r.payload,r.hasil_id)=(t,v.permintaan_id,'conversion_lot72',v.payload,v.id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Isian atau nonce koreksi fisik tidak sesuai';END IF;
 RETURN lajur._pilihan_aktual_preview_lot72(v.payload->'input')IS DISTINCT FROM lajur._pilihan_aktual_preview_lot72(old.payload->'input');
END $$;

-- Canonical IDs owned by a lot document must only change through the same
-- versioned adapter. Legacy originals with no sidecar remain supported.
CREATE FUNCTION lajur._jaga_pemilik_konversi_lot72(p_id uuid,p_asal uuid,p_jenis text)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;old lajur.versi_konversi_lot72%ROWTYPE;v lajur.versi_konversi_lot72%ROWTYPE;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT *INTO old FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,canonical_id)=(t,p_asal);
 IF NOT FOUND THEN RETURN;END IF;
 SELECT *INTO v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,inverse_id)=(t,p_id);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan Ubah atau Hapus pada detail dokumen konversi lot agar riwayat tetap sesuai';END IF;
 IF(v.dokumen_id,v.asal_id,v.revisi,v.aksi,v.pengguna_id,v.prinsipal,v.prinsipal_oid,v.waktu)IS DISTINCT FROM
 (old.dokumen_id,old.id,old.revisi+1,CASE p_jenis WHEN'ubah'THEN'update'WHEN'hapus'THEN'delete'END,a,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user),CURRENT_TIMESTAMP)
 OR NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id,r.jalur,r.payload,r.hasil_id)=(t,v.permintaan_id,'conversion_lot72',v.payload,v.id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Koreksi tidak memakai versi dokumen konversi yang sah';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_pemilik_konversi_lot72(uuid,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

DO $canonical33$DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;anchor text;replacement text;new_body text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p
 WHERE oid=to_regprocedure('lajur._snapshot_aksi_konversi33(uuid,uuid,text,jsonb,bigint)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'eb338f100199713c29ef195c25f545854d0f6e540b2e7193ea3800bde176ea92'
 OR(attrs->>'prosecdef')::boolean IS DISTINCT FROM false OR attrs->>'provolatile'<>'s'
 OR attrs->'proconfig'IS DISTINCT FROM'["search_path=pg_catalog"]'::jsonb THEN RAISE EXCEPTION 'Exact canonical33 correction source required';END IF;
 anchor:=$a$IF((p_input->>'jumlah')::numeric,p_input->>'satuan',p_input->'bahan',p_input->'biaya',p_input->>'referensi') IS NOT DISTINCT FROM$a$;
 replacement:=$r$IF NOT p_physical_change AND((p_input->>'jumlah')::numeric,p_input->>'satuan',p_input->'bahan',p_input->'biaya',p_input->>'referensi') IS NOT DISTINCT FROM$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Exact canonical33 no-change guard required';END IF;
 new_body:=replace(src,anchor,replacement);
 EXECUTE 'CREATE FUNCTION lajur._snapshot_aksi_konversi33(p_id uuid,p_asal uuid,p_jenis text,p_input jsonb,p_before bigint,p_physical_change boolean)RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS '||quote_literal(new_body);
 -- Keep the existing five-argument owner/ACL/OID, including every old caller.
 -- Only a private, validated sidecar can extend its no-change decision.
 replacement:=$w$BEGIN
 PERFORM lajur._jaga_pemilik_konversi_lot72(p_id,p_asal,p_jenis);
 RETURN lajur._snapshot_aksi_konversi33(p_id,p_asal,p_jenis,p_input,p_before,
  CASE WHEN p_jenis='ubah'THEN lajur._perubahan_fisik_konversi_lot72(p_id,p_asal,p_input)ELSE false END);
END $w$;
 EXECUTE replace(definition,src,replacement);
 SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._snapshot_aksi_konversi33(uuid,uuid,text,jsonb,bigint)');
 IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Canonical33 attributes changed';END IF;
END $canonical33$;
REVOKE ALL ON FUNCTION lajur._perubahan_fisik_konversi_lot72(uuid,uuid,jsonb),lajur._snapshot_aksi_konversi33(uuid,uuid,text,jsonb,bigint,boolean)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Same extraction pattern already used by module33 for conversion30. There is
-- one physical correction writer: both the old public entry and the new locked
-- adapter delegate to its exact tail. Old early-XID/lock guards remain in place.
DO $tail33$DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;anchor text;head text;tail text;private_body text;args text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p
 WHERE oid=to_regprocedure('lajur.simpan_aksi_konversi33(uuid,uuid,uuid,text,text,jsonb)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'7b5aa581a5083ed59a2e87b63949cca5fd940675a3e295919e23d3b45728c3be' THEN
  RAISE EXCEPTION 'Exact canonical33 writer tail required';END IF;
 anchor:=E' snap:=lajur._snapshot_aksi_konversi33(';
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 OR strpos(src,E'\nBEGIN\n')=0 THEN RAISE EXCEPTION 'Canonical33 tail anchor changed';END IF;
 head:=substr(src,1,strpos(src,E'\nBEGIN\n')+length(E'\nBEGIN\n')-1);tail:=substr(src,strpos(src,anchor));
 private_body:=head||$init$
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT *INTO STRICT s FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,p_asal);
 body:=jsonb_build_object('id',p_id,'asal',p_asal,'permintaan',p_key,'fingerprint',p_fp,'jenis',p_jenis,'input',p_input);
 rid:=CASE WHEN p_jenis='ubah'THEN lajur._id_koreksi_konversi33(p_id,'pengganti')END;
 rkey:=CASE WHEN p_jenis='ubah'THEN lajur._id_koreksi_konversi33(p_key,'pengganti')END;
$init$||tail;
 EXECUTE replace(replace(definition,'lajur.simpan_aksi_konversi33(','lajur._catat_aksi_konversi_lot72('),src,private_body);
 args:='p_id,p_asal,p_key,p_fp,p_jenis,p_input';
 EXECUTE replace(definition,src,substr(src,1,strpos(src,anchor)-1)||' RETURN lajur._catat_aksi_konversi_lot72('||args||E');\nEND ');
 SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.simpan_aksi_konversi33(uuid,uuid,uuid,text,text,jsonb)');
 IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Canonical33 public attributes changed';END IF;
END $tail33$;
REVOKE ALL ON FUNCTION lajur._catat_aksi_konversi_lot72(uuid,uuid,uuid,text,text,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
