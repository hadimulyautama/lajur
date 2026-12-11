-- Asset dependency guards below the canonical acquisition mutex; known replay is preserved.
SET LOCAL ROLE lajur_pilot_owner;
DO $bridge_return74$
DECLARE c jsonb;before_attrs jsonb;after_attrs jsonb;semantic_attrs jsonb;source text;definition text;f oid;
BEGIN
 FOR c IN SELECT * FROM jsonb_array_elements($payload_return74$[{"signature": "lajur.balik_susut_fixture(uuid,uuid,uuid,uuid,jsonb,text)", "old": "\nDECLARE t uuid;a uuid;e lajur.entry_susut_kandidat%ROWTYPE;r lajur.koreksi_susut_kandidat%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;payload jsonb;snap jsonb;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();\n IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_event=p_source OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint koreksi tidak sah';END IF;\n payload:=jsonb_build_object('aset',p_asset,'asal',p_source,'event',p_event,'data',p_data,'fingerprint',p_fp);\n PERFORM lajur._mulai_request_keuangan_aset62(p_key,'koreksi_susut',payload,p_event);\n SELECT * INTO r FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(r.id,r.pengguna_id,r.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request koreksi berbeda';END IF;RETURN r.id;\n END IF;\n PERFORM lajur._kontrak_aset62();\n SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;\n PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;\n PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;\n snap:=lajur.snapshot_koreksi_susut_kandidat(p_asset,p_source,p_data);\n IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi/sumber berubah; tinjau ulang';END IF;\n SELECT * INTO STRICT e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,id)=(t,p_source);\n PERFORM lajur.balik_jurnal_berjejak(e.id,p_event,p_key,e.tanggal,'Pembalik penyusutan fixture · '||(p_data->>'referensi'));\n INSERT INTO lajur.koreksi_susut_kandidat VALUES(t,p_asset,p_source,p_event,p_key,a,p_event,e.tanggal,e.jumlah,payload,snap,current_timestamp);\n PERFORM lajur._selesai_request_keuangan_aset62(p_key,'koreksi_susut',payload,p_event);\n RETURN p_event;\nEND ", "new": "\nDECLARE t uuid;a uuid;e lajur.entry_susut_kandidat%ROWTYPE;r lajur.koreksi_susut_kandidat%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;payload jsonb;snap jsonb;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();\n IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_event=p_source OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint koreksi tidak sah';END IF;\n payload:=jsonb_build_object('aset',p_asset,'asal',p_source,'event',p_event,'data',p_data,'fingerprint',p_fp);\n PERFORM lajur._mulai_request_keuangan_aset62(p_key,'koreksi_susut',payload,p_event);\n SELECT * INTO r FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(r.id,r.pengguna_id,r.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request koreksi berbeda';END IF;RETURN r.id;\n END IF;\n PERFORM lajur._kontrak_aset62();\n SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;\n IF lajur._aset_diretur74(t,p.perolehan_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nilai buku sudah dipakai oleh retur aset aktif; perubahan penyusutan ditahan';END IF;\n PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;\n PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;\n snap:=lajur.snapshot_koreksi_susut_kandidat(p_asset,p_source,p_data);\n IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi/sumber berubah; tinjau ulang';END IF;\n SELECT * INTO STRICT e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,id)=(t,p_source);\n PERFORM lajur.balik_jurnal_berjejak(e.id,p_event,p_key,e.tanggal,'Pembalik penyusutan fixture · '||(p_data->>'referensi'));\n INSERT INTO lajur.koreksi_susut_kandidat VALUES(t,p_asset,p_source,p_event,p_key,a,p_event,e.tanggal,e.jumlah,payload,snap,current_timestamp);\n PERFORM lajur._selesai_request_keuangan_aset62(p_key,'koreksi_susut',payload,p_event);\n RETURN p_event;\nEND ", "old_sha256": "607155bda42bf0ab8a5b8f93051504663345905714d891c3e7df5f446d22f9aa", "semantic_attributes": {"probin": null, "procost": 100, "prokind": "f", "proname": "balik_susut_fixture", "prorows": 0, "pronargs": 6, "proconfig": ["search_path=pg_catalog"], "proretset": false, "prosecdef": true, "prosqlbody": null, "prosupport": "-", "proargmodes": null, "proargnames": ["p_asset", "p_source", "p_event", "p_key", "p_data", "p_fp"], "proisstrict": false, "proparallel": "u", "protrftypes": null, "provariadic": "0", "provolatile": "v", "proleakproof": false, "proargdefaults": null, "pronargdefaults": 0, "proacl": ["lajur_pilot_owner=X/lajur_pilot_owner"]}, "owner": "lajur_pilot_owner", "language": "plpgsql", "result": "uuid"}, {"signature": "lajur.jalankan_susut_aset62(uuid,integer,integer,uuid)", "old": "\nDECLARE t uuid;a uuid;role_id oid;j lajur.jadwal_susut63%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;\n e lajur.pelaksanaan_susut63%ROWTYPE;posted lajur.entry_susut_kandidat%ROWTYPE;\n attempt uuid:=gen_random_uuid();event_id uuid;post_key uuid;period_day date;bookday date;cutoff date;n integer;\n payload jsonb;snap jsonb;binding jsonb;fp text;state text:='berhasil';reason text:='';amount bigint:=0;\n journal uuid;depreciable numeric;prior_amount bigint;activation lajur.review_susut_posting_kandidat%ROWTYPE;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n PERFORM lajur._kontrak_aset62();\n SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63('sistem')k;\n IF p_akar IS NULL OR p_key IS NULL OR p_versi IS DISTINCT FROM 1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 THEN\n RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan penyusutan tidak sah';END IF;\n SELECT * INTO j FROM lajur.jadwal_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar);\n IF j.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal penyusutan perusahaan tidak tersedia';END IF;\n SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar);\n bookday:=lajur.tanggal_susut63(p.tanggal_mulai,p_ordinal);period_day:=date_trunc('month',bookday)::date;\n event_id:=lajur._identitas_susut63(t,p_akar,period_day,'jurnal');post_key:=lajur._identitas_susut63(t,p_akar,period_day,'posting');\n IF p_key IN(event_id,post_key,p_akar,j.id)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci percobaan harus terpisah dari kejadian buku';END IF;\n PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key,post_key]);\n SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);\n IF e.id IS NOT NULL THEN\n  IF(e.aset_id,e.versi,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id)THEN\n  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan dengan data berbeda';END IF;\n  RETURN lajur._hasil_susut63(t,e.id);\n END IF;\n -- Attempts occupy the existing global namespace as nonfinancial schedule\n -- receipts. Only the later canonical posting receipt requires journal evidence.\n PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);PERFORM lajur.cek_request_baru_biaya(t,p_key);\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,p.perolehan_id)FOR UPDATE;\n IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal)=(t,p_akar,p_ordinal)AND x.jenis IN('berhasil','nol');\n IF e.id IS NOT NULL THEN\n  state:='ulang';journal:=e.jurnal_id;amount:=e.jumlah;\n ELSE\n  SELECT coalesce(max(x.ordinal),0)+1 INTO n FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar)AND x.jenis IN('berhasil','nol');\n  IF(j.versi,n)IS DISTINCT FROM(p_versi,p_ordinal)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan penyusutan berubah; pilih ulang tanpa melewati periode';END IF;\n  IF p_ordinal>j.jumlah_bulan THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL);END IF;\n  IF bookday>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN RETURN jsonb_build_object('jenis','belum_jatuh_tempo','jurnal',NULL,'tanggal',bookday);END IF;\n  SELECT(x.payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.aksi)=(t,p_akar,'hentikan');\n  IF cutoff IS NOT NULL AND bookday>=cutoff THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'tanggal',bookday);END IF;\n  IF EXISTS(SELECT FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal,x.jenis)=(t,p_akar,p_ordinal,'gagal')AND x.waktu>clock_timestamp()-interval'5 minutes')THEN\n  RETURN jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'tanggal',bookday);END IF;\n  BEGIN\n   IF EXISTS(SELECT FROM lajur.koreksi_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar))THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada pembalik penyusutan; otomatisasi tertahan untuk koreksi rencana';END IF;\n   -- Lock shared account/period configuration before final validation and posting.\n   PERFORM 1 FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_akar)FOR SHARE;\n   PERFORM 1 FROM lajur.rekening x WHERE x.perusahaan_id=t ORDER BY x.kode FOR SHARE;\n   PERFORM 1 FROM lajur.periode x WHERE x.perusahaan_id=t ORDER BY x.id FOR SHARE;\n   binding:=lajur.binding_susut_posting_kandidat(p_akar);\n   SELECT * INTO STRICT activation FROM lajur.review_susut_posting_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.id)=(t,p_akar,j.review_id);\n   IF activation.binding IS DISTINCT FROM binding OR(j.rencana_id,j.pertama,j.jumlah_bulan)IS DISTINCT FROM(p.id,lajur.tanggal_susut63(p.tanggal_mulai,1),(p.konfigurasi->>'umur_bulan')::integer)THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktivasi atau sumber berubah; otomatisasi tertahan';END IF;\n   IF(SELECT count(*)=1 AND bool_and(x.terbuka)FROM lajur.periode x WHERE x.perusahaan_id=t AND x.awal<=bookday AND x.akhir>=bookday)IS NOT TRUE THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode tanggal20 tertutup atau tidak tersedia; urutan tetap, tanggal tidak digeser';END IF;\n   depreciable:=p.basis-(p.konfigurasi->>'residu')::bigint;\n   prior_amount:=round(depreciable*(p_ordinal-1)/j.jumlah_bulan)::bigint;\n   amount:=round(depreciable*p_ordinal/j.jumlah_bulan)::bigint-prior_amount;\n   IF(SELECT coalesce(sum(x.jumlah),0)FROM lajur.entry_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar))IS DISTINCT FROM prior_amount THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akumulasi penyusutan dan urutan tidak cocok';END IF;\n   IF amount=0 THEN\n    state:='nol';\n   ELSE\n    snap:=lajur.snapshot_susut_posting_kandidat(p_akar,period_day);\n    fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');\n    journal:=lajur.posting_susut_fixture(p_akar,period_day,event_id,post_key,fp);\n    IF journal IS DISTINCT FROM event_id THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas jurnal otomatis berbeda';END IF;\n   END IF;\n  EXCEPTION WHEN SQLSTATE'P0003'THEN\n   GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;state:='gagal';reason:=left(reason,240);journal:=NULL;amount:=0;snap:=NULL;\n  END;\n END IF;\n payload:=jsonb_build_object('aset',p_akar,'jadwal',j.id,'versi',p_versi,'ordinal',p_ordinal,'asal','sistem','aturan',j.aturan,'tanggal',bookday);\n INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,'penyusutan',payload,attempt);\n INSERT INTO lajur.pelaksanaan_susut63(perusahaan_id,id,aset_id,jadwal_id,versi,ordinal,tanggal,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,jenis,alasan,jurnal_id,jumlah,snapshot)\n VALUES(t,attempt,p_akar,j.id,p_versi,p_ordinal,bookday,p_key,a,session_user,role_id,state,reason,journal,amount,\n  payload||jsonb_build_object('pelaksana','Sistem perusahaan','prinsipal',session_user,'prinsipal_oid',role_id,'aktivasi',to_jsonb(j),'perhitungan',snap));\n RETURN lajur._hasil_susut63(t,attempt);\nEND ", "new": "\nDECLARE t uuid;a uuid;role_id oid;j lajur.jadwal_susut63%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;\n e lajur.pelaksanaan_susut63%ROWTYPE;posted lajur.entry_susut_kandidat%ROWTYPE;\n attempt uuid:=gen_random_uuid();event_id uuid;post_key uuid;period_day date;bookday date;cutoff date;n integer;\n payload jsonb;snap jsonb;binding jsonb;fp text;state text:='berhasil';reason text:='';amount bigint:=0;\n journal uuid;depreciable numeric;prior_amount bigint;activation lajur.review_susut_posting_kandidat%ROWTYPE;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n PERFORM lajur._kontrak_aset62();\n SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63('sistem')k;\n IF p_akar IS NULL OR p_key IS NULL OR p_versi IS DISTINCT FROM 1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 THEN\n RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan penyusutan tidak sah';END IF;\n SELECT * INTO j FROM lajur.jadwal_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar);\n IF j.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal penyusutan perusahaan tidak tersedia';END IF;\n SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar);\n bookday:=lajur.tanggal_susut63(p.tanggal_mulai,p_ordinal);period_day:=date_trunc('month',bookday)::date;\n event_id:=lajur._identitas_susut63(t,p_akar,period_day,'jurnal');post_key:=lajur._identitas_susut63(t,p_akar,period_day,'posting');\n IF p_key IN(event_id,post_key,p_akar,j.id)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci percobaan harus terpisah dari kejadian buku';END IF;\n PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key,post_key]);\n SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);\n IF e.id IS NOT NULL THEN\n  IF(e.aset_id,e.versi,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id)THEN\n  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan dengan data berbeda';END IF;\n  RETURN lajur._hasil_susut63(t,e.id);\n END IF;\n -- Attempts occupy the existing global namespace as nonfinancial schedule\n -- receipts. Only the later canonical posting receipt requires journal evidence.\n PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);PERFORM lajur.cek_request_baru_biaya(t,p_key);\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,p.perolehan_id)FOR UPDATE;\n IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal)=(t,p_akar,p_ordinal)AND x.jenis IN('berhasil','nol');\n IF e.id IS NOT NULL THEN\n  state:='ulang';journal:=e.jurnal_id;amount:=e.jumlah;\n ELSE\n  IF lajur._aset_diretur74(t,p.perolehan_id)THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'alasan','Unit aset sudah diretur');END IF;\n  SELECT coalesce(max(x.ordinal),0)+1 INTO n FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar)AND x.jenis IN('berhasil','nol');\n  IF(j.versi,n)IS DISTINCT FROM(p_versi,p_ordinal)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan penyusutan berubah; pilih ulang tanpa melewati periode';END IF;\n  IF p_ordinal>j.jumlah_bulan THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL);END IF;\n  IF bookday>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN RETURN jsonb_build_object('jenis','belum_jatuh_tempo','jurnal',NULL,'tanggal',bookday);END IF;\n  SELECT(x.payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.aksi)=(t,p_akar,'hentikan');\n  IF cutoff IS NOT NULL AND bookday>=cutoff THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'tanggal',bookday);END IF;\n  IF EXISTS(SELECT FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal,x.jenis)=(t,p_akar,p_ordinal,'gagal')AND x.waktu>clock_timestamp()-interval'5 minutes')THEN\n  RETURN jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'tanggal',bookday);END IF;\n  BEGIN\n   IF EXISTS(SELECT FROM lajur.koreksi_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar))THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada pembalik penyusutan; otomatisasi tertahan untuk koreksi rencana';END IF;\n   -- Lock shared account/period configuration before final validation and posting.\n   PERFORM 1 FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_akar)FOR SHARE;\n   PERFORM 1 FROM lajur.rekening x WHERE x.perusahaan_id=t ORDER BY x.kode FOR SHARE;\n   PERFORM 1 FROM lajur.periode x WHERE x.perusahaan_id=t ORDER BY x.id FOR SHARE;\n   binding:=lajur.binding_susut_posting_kandidat(p_akar);\n   SELECT * INTO STRICT activation FROM lajur.review_susut_posting_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.id)=(t,p_akar,j.review_id);\n   IF activation.binding IS DISTINCT FROM binding OR(j.rencana_id,j.pertama,j.jumlah_bulan)IS DISTINCT FROM(p.id,lajur.tanggal_susut63(p.tanggal_mulai,1),(p.konfigurasi->>'umur_bulan')::integer)THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktivasi atau sumber berubah; otomatisasi tertahan';END IF;\n   IF(SELECT count(*)=1 AND bool_and(x.terbuka)FROM lajur.periode x WHERE x.perusahaan_id=t AND x.awal<=bookday AND x.akhir>=bookday)IS NOT TRUE THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode tanggal20 tertutup atau tidak tersedia; urutan tetap, tanggal tidak digeser';END IF;\n   depreciable:=p.basis-(p.konfigurasi->>'residu')::bigint;\n   prior_amount:=round(depreciable*(p_ordinal-1)/j.jumlah_bulan)::bigint;\n   amount:=round(depreciable*p_ordinal/j.jumlah_bulan)::bigint-prior_amount;\n   IF(SELECT coalesce(sum(x.jumlah),0)FROM lajur.entry_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar))IS DISTINCT FROM prior_amount THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akumulasi penyusutan dan urutan tidak cocok';END IF;\n   IF amount=0 THEN\n    state:='nol';\n   ELSE\n    snap:=lajur.snapshot_susut_posting_kandidat(p_akar,period_day);\n    fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');\n    journal:=lajur.posting_susut_fixture(p_akar,period_day,event_id,post_key,fp);\n    IF journal IS DISTINCT FROM event_id THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas jurnal otomatis berbeda';END IF;\n   END IF;\n  EXCEPTION WHEN SQLSTATE'P0003'THEN\n   GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;state:='gagal';reason:=left(reason,240);journal:=NULL;amount:=0;snap:=NULL;\n  END;\n END IF;\n payload:=jsonb_build_object('aset',p_akar,'jadwal',j.id,'versi',p_versi,'ordinal',p_ordinal,'asal','sistem','aturan',j.aturan,'tanggal',bookday);\n INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,'penyusutan',payload,attempt);\n INSERT INTO lajur.pelaksanaan_susut63(perusahaan_id,id,aset_id,jadwal_id,versi,ordinal,tanggal,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,jenis,alasan,jurnal_id,jumlah,snapshot)\n VALUES(t,attempt,p_akar,j.id,p_versi,p_ordinal,bookday,p_key,a,session_user,role_id,state,reason,journal,amount,\n  payload||jsonb_build_object('pelaksana','Sistem perusahaan','prinsipal',session_user,'prinsipal_oid',role_id,'aktivasi',to_jsonb(j),'perhitungan',snap));\n RETURN lajur._hasil_susut63(t,attempt);\nEND ", "old_sha256": "9018f0d1041fa5ffc09837412fac7a7c2bbf18c0066de7a704cffc341f0abf8d", "semantic_attributes": {"probin": null, "procost": 100, "prokind": "f", "proname": "jalankan_susut_aset62", "prorows": 0, "pronargs": 4, "proconfig": ["search_path=pg_catalog"], "proretset": false, "prosecdef": true, "prosqlbody": null, "prosupport": "-", "proargmodes": null, "proargnames": ["p_akar", "p_versi", "p_ordinal", "p_key"], "proisstrict": false, "proparallel": "u", "protrftypes": null, "provariadic": "0", "provolatile": "v", "proleakproof": false, "proargdefaults": null, "pronargdefaults": 0, "proacl": ["lajur_automation_executor=X/lajur_pilot_owner", "lajur_pilot_owner=X/lajur_pilot_owner"]}, "owner": "lajur_pilot_owner", "language": "plpgsql", "result": "jsonb"}, {"signature": "lajur.posting_susut_fixture(uuid,date,uuid,uuid,text)", "old": "\nDECLARE t uuid;a uuid;p lajur.rencana_susut_aset_kandidat%ROWTYPE;e lajur.entry_susut_kandidat%ROWTYPE;payload jsonb;snap jsonb;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('sistem');\n IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint posting tidak sah';END IF;\n payload:=jsonb_build_object('aset',p_asset,'aksi','posting_susut','periode',p_period,'event',p_event,'fingerprint',p_fp);\n PERFORM lajur._mulai_request_keuangan_aset62(p_key,'posting_susut',payload,p_event);\n SELECT * INTO e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(e.id,e.pengguna_id,e.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request posting berbeda';END IF;RETURN e.id;\n END IF;\n PERFORM lajur._kontrak_aset62();\n SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;\n PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;\n PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;\n snap:=lajur.snapshot_susut_posting_kandidat(p_asset,p_period);\n IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber/review/jadwal/jurnal berubah; tinjau ulang';END IF;\n INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Penyusutan otomatis Sistem · '||p_asset::text||' · '||p_period::text,\n jsonb_build_array(jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_beban','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_akumulasi','debit',0,'kredit',(snap->>'jumlah')::bigint)));\n PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal_buku')::date,p_key);\n INSERT INTO lajur.entry_susut_kandidat VALUES(t,p_asset,p_period,p_event,p_key,a,(snap->'review'->>'id')::uuid,p_event,(snap->>'tanggal_buku')::date,(snap->>'jumlah')::bigint,payload,snap,current_timestamp);\n PERFORM lajur._selesai_request_keuangan_aset62(p_key,'posting_susut',payload,p_event);\n RETURN p_event;\nEND ", "new": "\nDECLARE t uuid;a uuid;p lajur.rencana_susut_aset_kandidat%ROWTYPE;e lajur.entry_susut_kandidat%ROWTYPE;payload jsonb;snap jsonb;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('sistem');\n IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint posting tidak sah';END IF;\n payload:=jsonb_build_object('aset',p_asset,'aksi','posting_susut','periode',p_period,'event',p_event,'fingerprint',p_fp);\n PERFORM lajur._mulai_request_keuangan_aset62(p_key,'posting_susut',payload,p_event);\n SELECT * INTO e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(e.id,e.pengguna_id,e.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request posting berbeda';END IF;RETURN e.id;\n END IF;\n PERFORM lajur._kontrak_aset62();\n SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;\n IF lajur._aset_diretur74(t,p.perolehan_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nilai buku sudah dipakai oleh retur aset aktif; perubahan penyusutan ditahan';END IF;\n PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;\n PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;\n snap:=lajur.snapshot_susut_posting_kandidat(p_asset,p_period);\n IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber/review/jadwal/jurnal berubah; tinjau ulang';END IF;\n INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Penyusutan otomatis Sistem · '||p_asset::text||' · '||p_period::text,\n jsonb_build_array(jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_beban','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_akumulasi','debit',0,'kredit',(snap->>'jumlah')::bigint)));\n PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal_buku')::date,p_key);\n INSERT INTO lajur.entry_susut_kandidat VALUES(t,p_asset,p_period,p_event,p_key,a,(snap->'review'->>'id')::uuid,p_event,(snap->>'tanggal_buku')::date,(snap->>'jumlah')::bigint,payload,snap,current_timestamp);\n PERFORM lajur._selesai_request_keuangan_aset62(p_key,'posting_susut',payload,p_event);\n RETURN p_event;\nEND ", "old_sha256": "424c50dd56df98651a74de0c78fb13694148fc62a7d6c674bc097aabdc86d015", "semantic_attributes": {"probin": null, "procost": 100, "prokind": "f", "proname": "posting_susut_fixture", "prorows": 0, "pronargs": 5, "proconfig": ["search_path=pg_catalog"], "proretset": false, "prosecdef": true, "prosqlbody": null, "prosupport": "-", "proargmodes": null, "proargnames": ["p_asset", "p_period", "p_event", "p_key", "p_fp"], "proisstrict": false, "proparallel": "u", "protrftypes": null, "provariadic": "0", "provolatile": "v", "proleakproof": false, "proargdefaults": null, "pronargdefaults": 0, "proacl": ["lajur_pilot_owner=X/lajur_pilot_owner"]}, "owner": "lajur_pilot_owner", "language": "plpgsql", "result": "uuid"}, {"signature": "lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)", "old": "\nDECLARE t uuid;a uuid;payload jsonb;snap jsonb;r lajur.event_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;profile lajur.profil_nonstok_kandidat%ROWTYPE;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();\n IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id,id)=(t,p_id,p_asal)AND jenis IN('dp','alokasi')))THEN\n  RETURN lajur._simpan_uang_muka_pengadaan65('aset_legacy',p_id,p_event,p_key,p_aksi,p_data,p_asal,p_fp);\n END IF;\n IF p_key IS NULL OR p_event IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN\n RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request dan fingerprint wajib';END IF;\n payload:=jsonb_build_object('perolehan',p_id,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'fingerprint',p_fp);\n PERFORM lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));\n SELECT * INTO r FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(r.pengguna_id,r.payload)IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;\n  RETURN r.id;\n END IF;\n IF current_setting('transaction_isolation')<>'read committed' THEN\n  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting baru memerlukan READ COMMITTED; snapshot lama ditolak';\n END IF;\n PERFORM lajur._kontrak_aset62();\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)FOR UPDATE;\n IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n -- Lock the same source/master/account/period objects used in snapshot and canonical posting.\n PERFORM 1 FROM lajur.aset_register a JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id)\n WHERE(h.perusahaan_id,h.id)=(t,p_id)FOR SHARE OF a;\n PERFORM 1 FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,(SELECT aset_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))ORDER BY revisi FOR SHARE;\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;\n PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;\n PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(SELECT pemasok_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))FOR SHARE;\n snap:=lajur.snapshot_nonstok_kandidat(p_id,p_event,p_aksi,p_data,p_asal);\n IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo/bukti/akun/periode berubah. Tinjau ulang; isian tetap';END IF;\n IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_event))OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_event)OR EXISTS(SELECT FROM lajur.draf WHERE id=p_event)THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas event telah dipakai';END IF;\n -- A new nonce cannot repeat an already-recorded cash/business event.\n IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti event bisnis sudah dipakai';END IF;\n IF p_aksi='balik'THEN\n  SELECT * INTO STRICT src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_asal);\n  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_event,p_key,src.tanggal,'Pembalik aset nonstok sintetis · '||(snap->>'bisnis'));\n ELSE\n  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Aset nonstok sintetis · '||p_aksi||' · '||(snap->>'bisnis'),\n  CASE WHEN p_aksi='akui'AND snap->>'kontrak_ppn'='66'THEN snap->'baris'ELSE jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'jumlah')::bigint)) END);\n  PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal')::date,p_key);\n END IF;\n IF p_aksi='akui'THEN\n  UPDATE lajur.perolehan_nonstok_kandidat SET nomor_tagihan=btrim(p_data->>'nomor_tagihan'),tanggal_tagihan=(p_data->>'tanggal_tagihan')::date\n  WHERE(perusahaan_id,id)=(t,p_id)AND nomor_tagihan IS NULL;\n END IF;\n INSERT INTO lajur.event_nonstok_kandidat(perusahaan_id,id,perolehan_id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot,penerimaan_id,penerimaan_audit_id)\n VALUES(t,p_event,p_id,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',p_event,payload,snap,CASE WHEN p_aksi='akui'THEN(p_data->>'penerimaan_id')::uuid END,CASE WHEN p_aksi='akui'THEN(snap->'penerimaan'->'audit'->>'id')::uuid END);\n PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);\n RETURN p_event;\nEND ", "new": "\nDECLARE t uuid;a uuid;payload jsonb;snap jsonb;r lajur.event_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;profile lajur.profil_nonstok_kandidat%ROWTYPE;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();\n IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id,id)=(t,p_id,p_asal)AND jenis IN('dp','alokasi')))THEN\n  RETURN lajur._simpan_uang_muka_pengadaan65('aset_legacy',p_id,p_event,p_key,p_aksi,p_data,p_asal,p_fp);\n END IF;\n IF p_key IS NULL OR p_event IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN\n RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request dan fingerprint wajib';END IF;\n payload:=jsonb_build_object('perolehan',p_id,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'fingerprint',p_fp);\n PERFORM lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));\n SELECT * INTO r FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(r.pengguna_id,r.payload)IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;\n  RETURN r.id;\n END IF;\n IF current_setting('transaction_isolation')<>'read committed' THEN\n  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting baru memerlukan READ COMMITTED; snapshot lama ditolak';\n END IF;\n PERFORM lajur._kontrak_aset62();\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)FOR UPDATE;\n IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n IF p_aksi='balik'AND lajur._aset_diretur74(t,p_id)AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat return_source74 WHERE(return_source74.perusahaan_id,return_source74.perolehan_id,return_source74.id,return_source74.jenis)=(t,p_id,p_asal,'akui'))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan aset mempunyai retur aktif; jurnal asal tetap utuh';END IF;\n -- Lock the same source/master/account/period objects used in snapshot and canonical posting.\n PERFORM 1 FROM lajur.aset_register a JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id)\n WHERE(h.perusahaan_id,h.id)=(t,p_id)FOR SHARE OF a;\n PERFORM 1 FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,(SELECT aset_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))ORDER BY revisi FOR SHARE;\n PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;\n PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;\n PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(SELECT pemasok_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))FOR SHARE;\n snap:=lajur.snapshot_nonstok_kandidat(p_id,p_event,p_aksi,p_data,p_asal);\n IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo/bukti/akun/periode berubah. Tinjau ulang; isian tetap';END IF;\n IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_event))OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_event)OR EXISTS(SELECT FROM lajur.draf WHERE id=p_event)THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas event telah dipakai';END IF;\n -- A new nonce cannot repeat an already-recorded cash/business event.\n IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti event bisnis sudah dipakai';END IF;\n IF p_aksi='balik'THEN\n  SELECT * INTO STRICT src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_asal);\n  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_event,p_key,src.tanggal,'Pembalik aset nonstok sintetis · '||(snap->>'bisnis'));\n ELSE\n  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Aset nonstok sintetis · '||p_aksi||' · '||(snap->>'bisnis'),\n  CASE WHEN p_aksi='akui'AND snap->>'kontrak_ppn'='66'THEN snap->'baris'ELSE jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'jumlah')::bigint)) END);\n  PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal')::date,p_key);\n END IF;\n IF p_aksi='akui'THEN\n  UPDATE lajur.perolehan_nonstok_kandidat SET nomor_tagihan=btrim(p_data->>'nomor_tagihan'),tanggal_tagihan=(p_data->>'tanggal_tagihan')::date\n  WHERE(perusahaan_id,id)=(t,p_id)AND nomor_tagihan IS NULL;\n END IF;\n INSERT INTO lajur.event_nonstok_kandidat(perusahaan_id,id,perolehan_id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot,penerimaan_id,penerimaan_audit_id)\n VALUES(t,p_event,p_id,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',p_event,payload,snap,CASE WHEN p_aksi='akui'THEN(p_data->>'penerimaan_id')::uuid END,CASE WHEN p_aksi='akui'THEN(snap->'penerimaan'->'audit'->>'id')::uuid END);\n PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);\n RETURN p_event;\nEND ", "old_sha256": "ef777fcf578e2feb5043667ae3076683f817f2c5c65cf5c868daffaa146e5efa", "semantic_attributes": {"probin": null, "procost": 100, "prokind": "f", "proname": "simpan_nonstok_kandidat", "prorows": 0, "pronargs": 7, "proconfig": ["search_path=pg_catalog"], "proretset": false, "prosecdef": true, "prosqlbody": null, "prosupport": "-", "proargmodes": null, "proargnames": ["p_id", "p_event", "p_key", "p_aksi", "p_data", "p_asal", "p_fp"], "proisstrict": false, "proparallel": "u", "protrftypes": null, "provariadic": "0", "provolatile": "v", "proleakproof": false, "proargdefaults": null, "pronargdefaults": 0, "proacl": ["lajur_pilot_owner=X/lajur_pilot_owner"]}, "owner": "lajur_pilot_owner", "language": "plpgsql", "result": "uuid"}, {"signature": "lajur.simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)", "old": "\nDECLARE t uuid;a uuid;payload jsonb;receipt lajur.audit_rencana_susut_kandidat%ROWTYPE;\n asset lajur.aset_register%ROWTYPE;source lajur.event_nonstok_kandidat%ROWTYPE;\n plan lajur.rencana_susut_aset_kandidat%ROWTYPE;allowed text[];k text;start_day date;effective date;life int;residual bigint;blocked boolean;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();\n IF p_asset IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_action IS NULL OR p_action NOT IN('mulai','hentikan')OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'THEN\n RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas rencana tidak sah';END IF;\n payload:=jsonb_build_object('aset',p_asset,'aksi',p_action,'data',p_data);\n PERFORM lajur.klaim_request_aset_kandidat(p_key,'penyusutan',payload,p_event);\n SELECT * INTO receipt FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(receipt.id,receipt.pengguna_id,receipt.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request rencana berbeda';END IF;\n  RETURN receipt.id;\n END IF;\n allowed:=CASE WHEN p_action='mulai'THEN ARRAY['pengakuan_id','mulai','metode','umur_bulan','residu','prorata','kebijakan','alasan']ELSE ARRAY['efektif','kejadian','referensi','alasan','prorata']END;\n IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN\n RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field rencana berbeda';END IF;\n FOREACH k IN ARRAY allowed LOOP\n  IF jsonb_typeof(p_data->k)<>'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\\007F-\\009F]'THEN\n  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian rencana wajib teks sah';END IF;\n END LOOP;\n IF length(btrim(p_data->>'alasan'))=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan wajib';END IF;\n -- Discover source, then take the same acquisition lock as recognition/reversal.\n IF p_action='mulai'THEN\n  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,(p_data->>'pengakuan_id')::uuid);\n ELSE\n  SELECT * INTO STRICT plan FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);\n  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,plan.pengakuan_id);\n END IF;\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||source.perolehan_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id,aset_id)=(t,source.perolehan_id,p_asset)FOR UPDATE;\n IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;\n IF asset.mode<>'dengan'OR asset.tanggal_siap IS NULL OR source.jenis<>'akui'OR source.penerimaan_id IS NULL OR source.penerimaan_audit_id IS NULL\n OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,source.id))THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perlu pilihan Dengan, siap faktual dan pengakuan aktif berjejak';END IF;\n IF p_action='mulai'THEN\n  IF EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Mulai sudah ditetapkan; koreksi memerlukan jalur audit baru';END IF;\n  IF p_data->>'mulai'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'umur_bulan'!~'^[0-9]{1,4}$'OR p_data->>'residu'!~'^[0-9]{1,15}$'THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, umur dan residu eksplisit wajib';END IF;\n  start_day:=(p_data->>'mulai')::date;life:=(p_data->>'umur_bulan')::int;residual:=(p_data->>'residu')::bigint;\n  IF p_data->>'metode'<>'garis_lurus'OR p_data->>'prorata'<>'bulan_penuh'OR p_data->>'kebijakan'<>'buku_eksplisit'\n  OR life NOT BETWEEN 1 AND 1200 OR residual<0 OR residual>=source.jumlah OR NOT isfinite(start_day)\n  OR start_day<source.tanggal OR start_day<asset.tanggal_siap OR extract(year FROM lajur.tanggal_susut63(start_day,life))>9999 THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kombinasi fixture atau tanggal belum didukung; tanpa default HMU';END IF;\n  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=start_day AND akhir>=start_day)IS NOT TRUE THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode mulai tertutup atau belum dibuat; jangan geser tanggal';END IF;\n  INSERT INTO lajur.rencana_susut_aset_kandidat VALUES(t,p_asset,p_event,source.id,source.perolehan_id,source.jumlah,source.tanggal,asset.tanggal_siap,start_day,p_data);\n ELSE\n  IF EXISTS(SELECT FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'hentikan'))THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian permanen sudah ada; tidak ada lanjut/jeda';END IF;\n  IF p_data->>'efektif'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal efektif eksplisit wajib';END IF;\n  effective:=(p_data->>'efektif')::date;life:=(plan.konfigurasi->>'umur_bulan')::int;\n  IF NOT isfinite(effective)OR effective<plan.tanggal_mulai OR p_data->>'prorata'<>'batas_jadwal'\n  OR p_data->>'kejadian'<>'penghentian_permanen'OR length(btrim(p_data->>'referensi'))=0 THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kejadian penghentian fixture tidak sah; perlu review Finance';END IF;\n  IF to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN\n   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2 AND tanggal>=$3)'INTO blocked USING t,p_asset,effective;\n   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian melintasi entry; perlu koreksi berotorisasi, jurnal asli tetap';END IF;\n  END IF;\n  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=effective AND akhir>=effective)IS NOT TRUE THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode penghentian tertutup; jangan backdate';END IF;\n END IF;\n INSERT INTO lajur.audit_rencana_susut_kandidat VALUES(t,p_asset,p_event,p_key,a,p_action,payload,current_timestamp);\n RETURN p_event;\nEND ", "new": "\nDECLARE t uuid;a uuid;payload jsonb;receipt lajur.audit_rencana_susut_kandidat%ROWTYPE;\n asset lajur.aset_register%ROWTYPE;source lajur.event_nonstok_kandidat%ROWTYPE;\n plan lajur.rencana_susut_aset_kandidat%ROWTYPE;allowed text[];k text;start_day date;effective date;life int;residual bigint;blocked boolean;\nBEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();\n IF p_asset IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_action IS NULL OR p_action NOT IN('mulai','hentikan')OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'THEN\n RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas rencana tidak sah';END IF;\n payload:=jsonb_build_object('aset',p_asset,'aksi',p_action,'data',p_data);\n PERFORM lajur.klaim_request_aset_kandidat(p_key,'penyusutan',payload,p_event);\n SELECT * INTO receipt FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);\n IF FOUND THEN\n  IF(receipt.id,receipt.pengguna_id,receipt.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request rencana berbeda';END IF;\n  RETURN receipt.id;\n END IF;\n allowed:=CASE WHEN p_action='mulai'THEN ARRAY['pengakuan_id','mulai','metode','umur_bulan','residu','prorata','kebijakan','alasan']ELSE ARRAY['efektif','kejadian','referensi','alasan','prorata']END;\n IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN\n RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field rencana berbeda';END IF;\n FOREACH k IN ARRAY allowed LOOP\n  IF jsonb_typeof(p_data->k)<>'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\\007F-\\009F]'THEN\n  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian rencana wajib teks sah';END IF;\n END LOOP;\n IF length(btrim(p_data->>'alasan'))=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan wajib';END IF;\n -- Discover source, then take the same acquisition lock as recognition/reversal.\n IF p_action='mulai'THEN\n  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,(p_data->>'pengakuan_id')::uuid);\n ELSE\n  SELECT * INTO STRICT plan FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);\n  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,plan.pengakuan_id);\n END IF;\n PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));\n PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||source.perolehan_id::text,0));\n PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id,aset_id)=(t,source.perolehan_id,p_asset)FOR UPDATE;\n IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;\n IF p_action='mulai'AND lajur._aset_diretur74(t,source.perolehan_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit aset sudah diretur; penyusutan baru tidak dapat diaktifkan';END IF;\n SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;\n IF asset.mode<>'dengan'OR asset.tanggal_siap IS NULL OR source.jenis<>'akui'OR source.penerimaan_id IS NULL OR source.penerimaan_audit_id IS NULL\n OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,source.id))THEN\n RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perlu pilihan Dengan, siap faktual dan pengakuan aktif berjejak';END IF;\n IF p_action='mulai'THEN\n  IF EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Mulai sudah ditetapkan; koreksi memerlukan jalur audit baru';END IF;\n  IF p_data->>'mulai'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'umur_bulan'!~'^[0-9]{1,4}$'OR p_data->>'residu'!~'^[0-9]{1,15}$'THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, umur dan residu eksplisit wajib';END IF;\n  start_day:=(p_data->>'mulai')::date;life:=(p_data->>'umur_bulan')::int;residual:=(p_data->>'residu')::bigint;\n  IF p_data->>'metode'<>'garis_lurus'OR p_data->>'prorata'<>'bulan_penuh'OR p_data->>'kebijakan'<>'buku_eksplisit'\n  OR life NOT BETWEEN 1 AND 1200 OR residual<0 OR residual>=source.jumlah OR NOT isfinite(start_day)\n  OR start_day<source.tanggal OR start_day<asset.tanggal_siap OR extract(year FROM lajur.tanggal_susut63(start_day,life))>9999 THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kombinasi fixture atau tanggal belum didukung; tanpa default HMU';END IF;\n  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=start_day AND akhir>=start_day)IS NOT TRUE THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode mulai tertutup atau belum dibuat; jangan geser tanggal';END IF;\n  INSERT INTO lajur.rencana_susut_aset_kandidat VALUES(t,p_asset,p_event,source.id,source.perolehan_id,source.jumlah,source.tanggal,asset.tanggal_siap,start_day,p_data);\n ELSE\n  IF EXISTS(SELECT FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'hentikan'))THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian permanen sudah ada; tidak ada lanjut/jeda';END IF;\n  IF p_data->>'efektif'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal efektif eksplisit wajib';END IF;\n  effective:=(p_data->>'efektif')::date;life:=(plan.konfigurasi->>'umur_bulan')::int;\n  IF NOT isfinite(effective)OR effective<plan.tanggal_mulai OR p_data->>'prorata'<>'batas_jadwal'\n  OR p_data->>'kejadian'<>'penghentian_permanen'OR length(btrim(p_data->>'referensi'))=0 THEN\n   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kejadian penghentian fixture tidak sah; perlu review Finance';END IF;\n  IF to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN\n   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2 AND tanggal>=$3)'INTO blocked USING t,p_asset,effective;\n   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian melintasi entry; perlu koreksi berotorisasi, jurnal asli tetap';END IF;\n  END IF;\n  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=effective AND akhir>=effective)IS NOT TRUE THEN\n   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode penghentian tertutup; jangan backdate';END IF;\n END IF;\n INSERT INTO lajur.audit_rencana_susut_kandidat VALUES(t,p_asset,p_event,p_key,a,p_action,payload,current_timestamp);\n RETURN p_event;\nEND ", "old_sha256": "bb6ee24ae5a82d659cc76cd4fb39144e34a715b8107ba57069790bb56f2b44a7", "semantic_attributes": {"probin": null, "procost": 100, "prokind": "f", "proname": "simpan_rencana_susut_kandidat", "prorows": 0, "pronargs": 5, "proconfig": ["search_path=pg_catalog"], "proretset": false, "prosecdef": true, "prosqlbody": null, "prosupport": "-", "proargmodes": null, "proargnames": ["p_asset", "p_event", "p_key", "p_action", "p_data"], "proisstrict": false, "proparallel": "u", "protrftypes": null, "provariadic": "0", "provolatile": "v", "proleakproof": false, "proargdefaults": null, "pronargdefaults": 0, "proacl": ["lajur_pilot_owner=X/lajur_pilot_owner"]}, "owner": "lajur_pilot_owner", "language": "plpgsql", "result": "uuid"}]$payload_return74$::jsonb)LOOP
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'INTO STRICT source,definition,before_attrs
   FROM pg_proc p WHERE oid=to_regprocedure(c->>'signature');
  f:=to_regprocedure(c->>'signature');
  SELECT(to_jsonb(p)-ARRAY['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl','prosrc'])
   ||jsonb_build_object('proacl',ARRAY(SELECT a::text FROM unnest(coalesce(p.proacl,acldefault('f',p.proowner)))a ORDER BY a::text))
   INTO STRICT semantic_attrs FROM pg_proc p WHERE p.oid=f;
  IF semantic_attrs IS DISTINCT FROM c->'semantic_attributes'
   OR(SELECT pg_get_userbyid(proowner)FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'owner'
   OR(SELECT l.lanname FROM pg_proc p JOIN pg_language l ON l.oid=p.prolang WHERE p.oid=f)IS DISTINCT FROM c->>'language'
   OR pg_get_function_result(f)IS DISTINCT FROM c->>'result'THEN
    RAISE EXCEPTION 'Return74 predecessor semantic attributes drifted: %',c->>'signature';END IF;
  IF source IS DISTINCT FROM c->>'old'OR encode(sha256(convert_to(source,'UTF8')),'hex')IS DISTINCT FROM c->>'old_sha256'THEN
   RAISE EXCEPTION 'Exact73 return body differs: %',c->>'signature';END IF;
  EXECUTE replace(definition,source,c->>'new');
  SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE oid=to_regprocedure(c->>'signature');
  IF before_attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Return74 function attributes changed: %',c->>'signature';END IF;
 END LOOP;
END $bridge_return74$;

DO $view_asset74$DECLARE old text;before_attrs jsonb;after_attrs jsonb;BEGIN
 SELECT pg_get_viewdef(c.oid,true),to_jsonb(c)INTO STRICT old,before_attrs FROM pg_class c WHERE c.oid='lajur.peristiwa_stok'::regclass;
 IF encode(sha256(convert_to(old,'UTF8')),'hex')<>'4184d433d00b2866aa0119fc9b9661083354925b91795ce790ef36fc47d77438'THEN RAISE EXCEPTION 'Exact physical view predecessor differs';END IF;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true)AS '||$new_view_asset74$ SELECT e.perusahaan_id,
    e.gudang_id,
    e.produk_id,
    e.tanggal,
    e.urutan_efektif,
    e.dokumen_id,
    e.akar_id,
    e.jurnal_id,
    e.nomor,
    e.versi,
    e.jenis,
    e.perubahan_jumlah,
    e.perubahan_nilai,
    e.akun_persediaan,
    e.snapshot,
    e.gudang_snapshot,
    e.waktu,
    e.kelas_urutan,
    e.ordinal_fisik,
        CASE
            WHEN e.jenis ~~ 'transfer_%'::text THEN 'transfer'::text
            ELSE 'saldo_awal'::text
        END AS modul_fisik
   FROM ( SELECT h.perusahaan_id,
            h.gudang_id,
            i.produk_id,
            h.tanggal,
            h.versi * 2 - 1 AS urutan_efektif,
            h.id AS dokumen_id,
            h.akar_id,
            h.jurnal_id,
            h.nomor,
            h.versi,
                CASE
                    WHEN h.versi = 1 THEN 'awal'::text
                    ELSE 'ganti'::text
                END AS jenis,
            i.jumlah_dasar AS perubahan_jumlah,
            i.nilai::numeric AS perubahan_nilai,
            i.akun_persediaan,
            i.snapshot,
            h.snapshot -> 'gudang'::text AS gudang_snapshot,
            h.waktu,
            0::smallint AS kelas_urutan,
            0::bigint AS ordinal_fisik
           FROM lajur.saldo_awal_stok h
             JOIN lajur.item_saldo_awal_stok i ON i.perusahaan_id = h.perusahaan_id AND i.dokumen_id = h.id
          WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
                   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
        UNION ALL
         SELECT h.perusahaan_id,
            s.gudang_id,
            i.produk_id,
            h.tanggal,
            h.versi * 2 - 2,
            h.id,
            h.akar_id,
            h.pembalik_id,
            h.nomor,
            h.versi,
            'balik'::text AS jenis,
            - i.jumlah_dasar,
            - i.nilai::numeric,
            i.akun_persediaan,
            i.snapshot,
            s.snapshot -> 'gudang'::text,
            h.waktu,
            0::smallint AS int2,
            0::bigint AS int8
           FROM lajur.saldo_awal_stok h
             JOIN lajur.saldo_awal_stok s ON s.perusahaan_id = h.perusahaan_id AND s.id = h.asal_id
             JOIN lajur.item_saldo_awal_stok i ON i.perusahaan_id = s.perusahaan_id AND i.dokumen_id = s.id
          WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
                   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
        UNION ALL
         SELECT h.perusahaan_id,
            leg.gudang,
            h.produk_id,
            h.tanggal,
            0,
            h.id,
            COALESCE(h.asal_id, h.id) AS "coalesce",
            NULL::uuid AS uuid,
            h.nomor,
                CASE
                    WHEN h.jenis = 'pindah'::text THEN 1
                    ELSE 2
                END AS "case",
                CASE
                    WHEN h.jenis = 'pindah'::text THEN 'transfer_'::text
                    ELSE 'transfer_balik_'::text
                END ||
                CASE
                    WHEN (leg.tanda *
                    CASE
                        WHEN h.jenis = 'pindah'::text THEN 1
                        ELSE '-1'::integer
                    END) < 0 THEN 'keluar'::text
                    ELSE 'masuk'::text
                END,
            h.jumlah_dasar * leg.tanda::numeric *
                CASE
                    WHEN h.jenis = 'pindah'::text THEN 1
                    ELSE '-1'::integer
                END::numeric,
            h.nilai * leg.tanda::numeric *
                CASE
                    WHEN h.jenis = 'pindah'::text THEN 1
                    ELSE '-1'::integer
                END::numeric,
            h.akun_persediaan,
            h.snapshot -> 'produk'::text,
            leg.gudang_snapshot,
            h.waktu,
            1::smallint AS int2,
            h.ordinal
           FROM lajur.transfer_stok h
             CROSS JOIN LATERAL ( VALUES (h.gudang_asal_id,'-1'::integer,h.snapshot -> 'gudang_asal'::text), (h.gudang_tujuan_id,1,h.snapshot -> 'gudang_tujuan'::text)) leg(gudang, tanda, gudang_snapshot)
          WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
                   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))) e
UNION ALL
 SELECT h.perusahaan_id,
    h.gudang_id,
    i.produk_id,
    h.tanggal,
    0 AS urutan_efektif,
    h.id AS dokumen_id,
    h.akar_id,
    h.jurnal_id,
    h.nomor,
    h.versi,
        CASE
            WHEN h.jenis = 'masuk'::text THEN 'pembelian_masuk'::text
            ELSE 'pembelian_balik'::text
        END AS jenis,
    i.jumlah_dasar *
        CASE
            WHEN h.jenis = 'masuk'::text THEN 1
            ELSE '-1'::integer
        END::numeric AS perubahan_jumlah,
    i.nilai::numeric *
        CASE
            WHEN h.jenis = 'masuk'::text THEN 1
            ELSE '-1'::integer
        END::numeric AS perubahan_nilai,
    i.akun_persediaan,
    i.snapshot,
    h.snapshot -> 'gudang'::text AS gudang_snapshot,
    h.waktu,
    1::smallint AS kelas_urutan,
    h.ordinal AS ordinal_fisik,
    'pembelian'::text AS modul_fisik
   FROM lajur.pembelian_barang_stok h
     JOIN lajur.item_pembelian_barang_stok i ON i.perusahaan_id = h.perusahaan_id AND i.dokumen_id = h.id
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT h.perusahaan_id,
    h.gudang_id,
    i.produk_id,
    h.tanggal,
    i.urutan::integer AS urutan_efektif,
    h.id AS dokumen_id,
    h.id AS akar_id,
    h.jurnal_id,
    h.nomor,
    1 AS versi,
    'konversi_'::text || i.jenis AS jenis,
    i.jumlah_dasar *
        CASE
            WHEN i.jenis = 'bahan'::text THEN '-1'::integer
            ELSE 1
        END::numeric AS perubahan_jumlah,
    i.nilai::numeric *
        CASE
            WHEN i.jenis = 'bahan'::text THEN '-1'::integer
            ELSE 1
        END::numeric AS perubahan_nilai,
    i.akun_persediaan,
    i.snapshot,
    h.snapshot -> 'gudang'::text AS gudang_snapshot,
    h.waktu,
    1::smallint AS kelas_urutan,
    h.ordinal AS ordinal_fisik,
    'konversi'::text AS modul_fisik
   FROM lajur.konversi_produk h
     JOIN lajur.item_konversi_produk i ON i.perusahaan_id = h.perusahaan_id AND i.dokumen_id = h.id
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT h.perusahaan_id,
    h.gudang_id,
    i.produk_id,
    h.tanggal,
    1 AS urutan_efektif,
    h.id AS dokumen_id,
    h.id AS akar_id,
    h.jurnal_id,
    h.nomor,
    1 AS versi,
    'penjualan_keluar'::text AS jenis,
    - i.jumlah_dasar AS perubahan_jumlah,
    - i.hpp::numeric AS perubahan_nilai,
    i.akun_persediaan,
    i.snapshot,
    h.snapshot -> 'gudang'::text AS gudang_snapshot,
    h.waktu,
    1::smallint AS kelas_urutan,
    h.ordinal AS ordinal_fisik,
    'penjualan'::text AS modul_fisik
   FROM lajur.faktur_barang_stok h
     JOIN lajur.item_faktur_barang_stok i ON i.perusahaan_id = h.perusahaan_id AND i.dokumen_id = h.id
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT h.perusahaan_id,
    s.gudang_id,
    i.produk_id,
    s.tanggal,
    i.urutan::integer AS urutan_efektif,
    h.id AS dokumen_id,
    s.id AS akar_id,
    h.jurnal_id,
    s.nomor,
    1 AS versi,
    'konversi_balik_'::text || i.jenis AS jenis,
    i.jumlah_dasar *
        CASE
            WHEN i.jenis = 'bahan'::text THEN 1
            ELSE '-1'::integer
        END::numeric AS perubahan_jumlah,
    i.nilai::numeric *
        CASE
            WHEN i.jenis = 'bahan'::text THEN 1
            ELSE '-1'::integer
        END::numeric AS perubahan_nilai,
    i.akun_persediaan,
    i.snapshot,
    s.snapshot -> 'gudang'::text AS gudang_snapshot,
    h.waktu,
    1::smallint AS kelas_urutan,
    h.ordinal AS ordinal_fisik,
    'konversi'::text AS modul_fisik
   FROM lajur.koreksi_konversi_produk h
     JOIN lajur.konversi_produk s ON s.perusahaan_id = h.perusahaan_id AND s.id = h.asal_id
     JOIN lajur.item_konversi_produk i ON i.perusahaan_id = s.perusahaan_id AND i.dokumen_id = s.id
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT v.perusahaan_id,
    v.gudang_id,
    v.produk_id,
    v.tanggal,
    v.revisi AS urutan_efektif,
    v.id AS dokumen_id,
    v.akar_id,
    v.jurnal_id,
    h.nomor,
    1 AS versi,
    'pengiriman_keluar'::text AS jenis,
    - v.jumlah_dasar AS perubahan_jumlah,
    - v.hpp::numeric AS perubahan_nilai,
    v.akun_persediaan,
    v.snapshot -> 'item'::text AS snapshot,
    v.snapshot -> 'gudang'::text AS gudang_snapshot,
    v.waktu,
    1::smallint AS kelas_urutan,
    v.ordinal_keluar AS ordinal_fisik,
    'pengiriman'::text AS modul_fisik
   FROM lajur.versi_pengiriman46 v
     JOIN lajur.pengiriman46 h ON h.perusahaan_id = v.perusahaan_id AND h.id = v.akar_id
  WHERE v.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id))) AND v.ordinal_keluar IS NOT NULL
UNION ALL
 SELECT v.perusahaan_id,
    s.gudang_id,
    s.produk_id,
    v.tanggal,
    v.revisi AS urutan_efektif,
    v.id AS dokumen_id,
    v.akar_id,
    v.pembalik_id AS jurnal_id,
    h.nomor,
    1 AS versi,
    'pengiriman_balik'::text AS jenis,
    s.jumlah_dasar AS perubahan_jumlah,
    s.hpp::numeric AS perubahan_nilai,
    s.akun_persediaan,
    s.snapshot -> 'item'::text AS snapshot,
    s.snapshot -> 'gudang'::text AS gudang_snapshot,
    v.waktu,
    1::smallint AS kelas_urutan,
    v.ordinal_balik AS ordinal_fisik,
    'pengiriman_balik'::text AS modul_fisik
   FROM lajur.versi_pengiriman46 v
     JOIN lajur.versi_pengiriman46 s ON s.perusahaan_id = v.perusahaan_id AND s.id = v.asal_id
     JOIN lajur.pengiriman46 h ON h.perusahaan_id = v.perusahaan_id AND h.id = v.akar_id
  WHERE v.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id))) AND v.ordinal_balik IS NOT NULL
UNION ALL
 SELECT g.perusahaan_id,
    (i.value ->> 'gudang_id'::text)::uuid AS gudang_id,
    (i.value ->> 'produk'::text)::uuid AS produk_id,
    e.tanggal,
    e.revisi AS urutan_efektif,
    e.id AS dokumen_id,
    e.akar_id,
    (g.snapshot ->> 'jurnal_id'::text)::uuid AS jurnal_id,
    a.nomor,
    (i.value ->> 'urutan'::text)::integer AS versi,
        CASE g.kaki
            WHEN 'keluar'::text THEN 'penjualan_keluar'::text
            WHEN 'balik'::text THEN 'penjualan_balik'::text
            WHEN 'retur'::text THEN 'retur_masuk'::text
            ELSE 'retur_balik'::text
        END AS jenis,
        CASE
            WHEN g.kaki = ANY (ARRAY['keluar'::text, 'retur_balik'::text]) THEN '-1'::integer
            ELSE 1
        END::numeric * ((i.value ->> 'jumlah_dasar'::text)::numeric) AS perubahan_jumlah,
        CASE
            WHEN g.kaki = ANY (ARRAY['keluar'::text, 'retur_balik'::text]) THEN '-1'::integer
            ELSE 1
        END::numeric * ((i.value ->> 'hpp_minor'::text)::numeric) AS perubahan_nilai,
    i.value ->> 'akun_persediaan'::text AS akun_persediaan,
    i.value AS snapshot,
    g.snapshot -> 'gudang'::text AS gudang_snapshot,
    e.waktu,
    1::smallint AS kelas_urutan,
    g.ordinal AS ordinal_fisik,
        CASE g.kaki
            WHEN 'keluar'::text THEN 'tagihan47'::text
            WHEN 'balik'::text THEN 'tagihan47_balik'::text
            WHEN 'retur'::text THEN 'retur47'::text
            ELSE 'retur47_balik'::text
        END AS modul_fisik
   FROM lajur.gerakan_penjualan47 g
     JOIN lajur.peristiwa_penjualan47 e ON e.perusahaan_id = g.perusahaan_id AND e.id = g.peristiwa_id
     JOIN lajur.akar_penjualan47 a ON a.perusahaan_id = e.perusahaan_id AND a.id = e.akar_id
     CROSS JOIN LATERAL jsonb_array_elements(g.snapshot -> 'item'::text) i(value)
  WHERE g.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT h.perusahaan_id,
    h.gudang_id,
    i.produk_id,
    h.tanggal,
    0 AS urutan_efektif,
    h.id AS dokumen_id,
    h.dokumen_id AS akar_id,
    h.jurnal_id,
    h.nomor,
    v.revisi AS versi,
    'penerimaan_'::text || h.jenis AS jenis,
        CASE
            WHEN h.jenis = 'balik'::text THEN - i.jumlah_dasar
            ELSE i.jumlah_dasar
        END AS perubahan_jumlah,
        CASE
            WHEN h.jenis = 'balik'::text THEN - i.nilai_minor::numeric
            ELSE i.nilai_minor::numeric
        END AS perubahan_nilai,
    i.akun_persediaan,
    i.snapshot,
    h.snapshot -> 'gudang'::text AS gudang_snapshot,
    h.waktu,
    1::smallint AS kelas_urutan,
    h.ordinal AS ordinal_fisik,
    'penerimaan'::text AS modul_fisik
   FROM lajur.leg_penerimaan_barang68 h
     JOIN lajur.item_leg_penerimaan68 i ON i.perusahaan_id = h.perusahaan_id AND i.dokumen_id = h.id
     JOIN lajur.versi_penerimaan_barang68 v ON v.perusahaan_id = h.perusahaan_id AND v.id = h.versi_id
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT l.perusahaan_id,
    i.gudang_id,
    i.produk_id,
    l.tanggal,
    0 AS urutan_efektif,
    l.id AS dokumen_id,
    h.id AS akar_id,
    l.jurnal_id,
    h.nomor,
    v.revisi AS versi,
    'retur_pembelian_'::text || l.jenis AS jenis,
        CASE
            WHEN l.jenis = 'balik'::text THEN i.jumlah_dasar
            ELSE - i.jumlah_dasar
        END AS perubahan_jumlah,
        CASE
            WHEN l.jenis = 'balik'::text THEN i.nilai_minor::numeric
            ELSE - i.nilai_minor::numeric
        END AS perubahan_nilai,
    i.akun_persediaan,
    i.snapshot,
    (original_version.snapshot -> 'source'::text) -> 'warehouse'::text AS gudang_snapshot,
    l.waktu,
    1::smallint AS kelas_urutan,
    l.ordinal_stok AS ordinal_fisik,
    'retur_pembelian'::text AS modul_fisik
   FROM lajur.leg_penyelesaian69 l
     JOIN lajur.dokumen_penyelesaian69 h ON h.perusahaan_id = l.perusahaan_id AND h.id = l.dokumen_id
     JOIN lajur.versi_penyelesaian69 v ON v.perusahaan_id = l.perusahaan_id AND v.id = l.versi_id
     LEFT JOIN lajur.leg_penyelesaian69 original_leg ON original_leg.perusahaan_id = l.perusahaan_id AND original_leg.id = l.asal_id
     JOIN lajur.versi_penyelesaian69 original_version ON original_version.perusahaan_id = l.perusahaan_id AND original_version.id = COALESCE(original_leg.versi_id, l.versi_id)
     JOIN lajur.item_penyelesaian69 i ON i.perusahaan_id = h.perusahaan_id AND i.dokumen_id = h.id AND i.revisi = original_version.revisi
  WHERE h.jenis = 'return'::text AND l.ordinal_stok IS NOT NULL AND l.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)));$new_view_asset74$;
 SELECT to_jsonb(c)INTO STRICT after_attrs FROM pg_class c WHERE c.oid='lajur.peristiwa_stok'::regclass;
 IF before_attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Physical view attributes changed';END IF;
END $view_asset74$;

DO $view_asset74$DECLARE old text;before_attrs jsonb;after_attrs jsonb;BEGIN
 SELECT pg_get_viewdef(c.oid,true),to_jsonb(c)INTO STRICT old,before_attrs FROM pg_class c WHERE c.oid='lajur.dokumen_fisik_stok'::regclass;
 IF encode(sha256(convert_to(old,'UTF8')),'hex')<>'75279569072d1e5b06ab43dacefbd25c5c6491e4057e2aefe05b9bf7fe3cfd5c'THEN RAISE EXCEPTION 'Exact physical view predecessor differs';END IF;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true)AS '||$new_view_asset74$ SELECT transfer_stok.perusahaan_id,
    transfer_stok.ordinal,
    'transfer'::text AS modul,
    transfer_stok.id AS dokumen_id,
    transfer_stok.tanggal
   FROM lajur.transfer_stok
  WHERE transfer_stok.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT pembelian_barang_stok.perusahaan_id,
    pembelian_barang_stok.ordinal,
    'pembelian'::text AS modul,
    pembelian_barang_stok.id AS dokumen_id,
    pembelian_barang_stok.tanggal
   FROM lajur.pembelian_barang_stok
  WHERE pembelian_barang_stok.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT h.perusahaan_id,
    h.ordinal,
    'konversi'::text AS modul,
    h.id AS dokumen_id,
    h.tanggal
   FROM lajur.konversi_produk h
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT h.perusahaan_id,
    h.ordinal,
    'penjualan'::text AS modul,
    h.id AS dokumen_id,
    h.tanggal
   FROM lajur.faktur_barang_stok h
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT h.perusahaan_id,
    h.ordinal,
    'konversi_balik'::text AS modul,
    h.id AS dokumen_id,
    s.tanggal
   FROM lajur.koreksi_konversi_produk h
     JOIN lajur.konversi_produk s ON s.perusahaan_id = h.perusahaan_id AND s.id = h.asal_id
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT versi_pengiriman46.perusahaan_id,
    versi_pengiriman46.ordinal_keluar AS ordinal,
    'pengiriman'::text AS modul,
    versi_pengiriman46.id AS dokumen_id,
    versi_pengiriman46.tanggal
   FROM lajur.versi_pengiriman46
  WHERE versi_pengiriman46.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id))) AND versi_pengiriman46.ordinal_keluar IS NOT NULL
UNION ALL
 SELECT versi_pengiriman46.perusahaan_id,
    versi_pengiriman46.ordinal_balik AS ordinal,
    'pengiriman_balik'::text AS modul,
    versi_pengiriman46.id AS dokumen_id,
    versi_pengiriman46.tanggal
   FROM lajur.versi_pengiriman46
  WHERE versi_pengiriman46.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id))) AND versi_pengiriman46.ordinal_balik IS NOT NULL
UNION ALL
 SELECT g.perusahaan_id,
    g.ordinal,
        CASE g.kaki
            WHEN 'keluar'::text THEN 'tagihan47'::text
            WHEN 'balik'::text THEN 'tagihan47_balik'::text
            WHEN 'retur'::text THEN 'retur47'::text
            ELSE 'retur47_balik'::text
        END AS modul,
    g.peristiwa_id AS dokumen_id,
    e.tanggal
   FROM lajur.gerakan_penjualan47 g
     JOIN lajur.peristiwa_penjualan47 e ON e.perusahaan_id = g.perusahaan_id AND e.id = g.peristiwa_id
  WHERE g.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT h.perusahaan_id,
    h.ordinal,
    'penerimaan'::text AS modul,
    h.id AS dokumen_id,
    h.tanggal
   FROM lajur.leg_penerimaan_barang68 h
  WHERE h.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))
UNION ALL
 SELECT l.perusahaan_id,
    l.ordinal_stok AS ordinal,
    'retur_pembelian'::text AS modul,
    l.id AS dokumen_id,
    l.tanggal
   FROM lajur.leg_penyelesaian69 l
     JOIN lajur.dokumen_penyelesaian69 h ON h.perusahaan_id = l.perusahaan_id AND h.id = l.dokumen_id
  WHERE h.jenis = 'return'::text AND l.ordinal_stok IS NOT NULL AND l.perusahaan_id = (( SELECT konteks.perusahaan_id
           FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)));$new_view_asset74$;
 SELECT to_jsonb(c)INTO STRICT after_attrs FROM pg_class c WHERE c.oid='lajur.dokumen_fisik_stok'::regclass;
 IF before_attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Physical view attributes changed';END IF;
END $view_asset74$;
