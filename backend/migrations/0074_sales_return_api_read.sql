-- Inactive bounded read models over canonical native tables. No write/adoption.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._ringkas_retur_api74(t uuid,p_event uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $summaryapi74$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;h lajur.retur_penjualan47%ROWTYPE;
 customer jsonb;base jsonb;number text;source_number text;origin text;path text;
BEGIN
 SELECT * INTO e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,p_event,'retur');
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Retur tidak tersedia pada perusahaan ini';END IF;
 SELECT * INTO STRICT h FROM lajur.retur_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,e.id);
 SELECT nomor INTO STRICT number FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,e.akar_id,'retur');
 IF h.pengiriman46_versi_id IS NOT NULL THEN
  SELECT v.snapshot->'pesanan'->'pelanggan',s.nomor INTO STRICT customer,source_number
   FROM lajur.versi_pengiriman46 v JOIN lajur.pengiriman46 s ON(s.perusahaan_id,s.id)=(v.perusahaan_id,v.akar_id)
   WHERE(v.perusahaan_id,v.id)=(t,h.pengiriman46_versi_id);
  origin:='unbilled_delivery';path:='/penjualan/retur/dokumen/'||e.akar_id::text;
 ELSE
  -- Native50 stores base minus snapshot; the pinned invoice event/legacy31
  -- source, not today's contact name, carries the original customer label.
  base:=e.snapshot->'tagihan';source_number:=base->>'nomor';
  IF base->>'peristiwa_id'IS NOT NULL THEN
   SELECT snapshot->'pelanggan'INTO customer FROM lajur.peristiwa_penjualan47
    WHERE(perusahaan_id,id,jenis)=(t,(base->>'peristiwa_id')::uuid,'tagihan');
  ELSE
   SELECT snapshot->'pelanggan'INTO customer FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,(base->>'id')::uuid);
  END IF;
  origin:='invoice';path:='/penjualan/barang/retur/'||e.akar_id::text;
 END IF;
 IF customer->>'id'IS NOT NULL AND(customer->>'id')::uuid IS DISTINCT FROM h.pelanggan_id THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pelanggan retur berbeda dari snapshot sumber';END IF;
 RETURN jsonb_build_object('document_id',e.akar_id,'event_id',e.id,'revision',e.revisi,'number',number,'date',e.tanggal,
  'customer',jsonb_build_object('value',h.pelanggan_id,'label',coalesce(customer->>'nama','Nama pelanggan sumber belum tersedia')),
  'total_minor',h.total_minor::text,'status',CASE WHEN e.aksi IN('hapus','balik')THEN'deleted'ELSE'active'END,
  'origin',origin,'source_number',coalesce(source_number,'Dokumen sumber'),'detail_path',path);
END $summaryapi74$;
REVOKE ALL ON FUNCTION lajur._ringkas_retur_api74(uuid,uuid)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._detail_retur_api74(t uuid,p_akar uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $detailapi74$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;h lajur.retur_penjualan47%ROWTYPE;source jsonb;raw jsonb;input jsonb;actions jsonb;
 warehouse jsonb;reason text;can_change boolean:=true;can_duplicate boolean;open_period boolean;
BEGIN
 SELECT * INTO e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis)=(t,p_akar,'retur')ORDER BY revisi DESC LIMIT 1;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Retur tidak tersedia pada perusahaan ini';END IF;
 SELECT * INTO STRICT h FROM lajur.retur_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,e.id);
 IF h.pengiriman46_versi_id IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur tagihan dibuka melalui detail tagihan yang sudah tersedia';END IF;
 raw:=e.snapshot->'isian';
 IF jsonb_array_length(raw->'item')<>1 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Isian asal retur Pengiriman belum lengkap';END IF;
 source:=lajur._sumber_retur_api74(t,(e.payload->'source'->>'document_id')::uuid,h.pengiriman46_versi_id,NULL);
 SELECT jsonb_build_object('value',id,'label',nama)INTO STRICT warehouse FROM lajur.gudang
  WHERE(perusahaan_id,id)=(t,(raw->'item'->0->>'gudang')::uuid);
 input:=jsonb_build_object('returned_on',raw->>'tanggal','items',jsonb_build_array(jsonb_build_object(
  'source_id',raw->'item'->0->>'sumber','quantity',raw->'item'->0->>'jumlah','destination_warehouse_id',raw->'item'->0->>'gudang')),
  'fiscal_evidence',CASE WHEN raw->>'referensi_pajak'<>''OR raw->>'tanggal_pajak'<>''OR(raw->>'dokumen_pajak_sah')::boolean
   THEN jsonb_build_object('reference',raw->>'referensi_pajak','document_on',raw->>'tanggal_pajak','confirmed',raw->'dokumen_pajak_sah')END);
 SELECT count(*)=1 AND bool_and(terbuka)INTO open_period FROM lajur.periode WHERE perusahaan_id=t AND e.tanggal BETWEEN awal AND akhir;
 IF e.aksi IN('hapus','balik')THEN can_change:=false;reason:='Retur sudah dihapus; catatan dan jurnal lama tetap tersedia.';
 ELSIF source->'current_capacity'='null'::jsonb OR source->'current_capacity'IS NULL THEN can_change:=false;reason:=source->>'hold_reason';
 ELSIF open_period IS DISTINCT FROM true THEN can_change:=false;reason:='Tanggal retur asal berada pada periode yang tidak terbuka.';
 ELSE
  -- Reuse the physical dependency guard. More detailed fiscal/source checks
  -- remain in the canonical preview and writer; no SQL error is treated as ACK.
  BEGIN PERFORM lajur._dasar_balik_retur50(t,e.id,NULL,NULL);
  EXCEPTION WHEN SQLSTATE 'P0003' OR SQLSTATE '22023' THEN
   can_change:=false;reason:='Ada aktivitas stok lanjutan atau periode tertahan. Koreksi retur terkait harus ditangani berurutan.';
  END;
 END IF;
 can_duplicate:=coalesce((source->'current_capacity'->>'can_create')::boolean,false);
 actions:=jsonb_build_object('update',jsonb_build_object('allowed',can_change,'reason',reason),
  'delete',jsonb_build_object('allowed',can_change,'reason',reason),
  'duplicate',jsonb_build_object('allowed',can_duplicate,'reason',CASE WHEN NOT can_duplicate THEN source->>'hold_reason'END));
 RETURN jsonb_build_object('document',jsonb_build_object('summary',lajur._ringkas_retur_api74(t,e.id),'source',e.payload->'source',
  'input',input,'destination_warehouse',warehouse,'reason',raw->>'alasan'),'source',source,'actions',actions);
END $detailapi74$;
REVOKE ALL ON FUNCTION lajur._detail_retur_api74(uuid,uuid)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._daftar_retur_api74(t uuid,p_q text,p_status text,p_page integer,p_size integer)
RETURNS jsonb LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $listapi74$
 WITH latest AS MATERIALIZED(
  SELECT DISTINCT ON(e.akar_id)e.* FROM lajur.peristiwa_penjualan47 e
  WHERE e.perusahaan_id=t AND e.jenis='retur'ORDER BY e.akar_id,e.revisi DESC),
 metadata AS(
  SELECT e.akar_id,e.id,e.revisi,e.tanggal,e.aksi,a.nomor,h.pelanggan_id,h.total_minor,h.pengiriman46_versi_id,
   coalesce(CASE WHEN h.pengiriman46_versi_id IS NOT NULL THEN e.snapshot#>>'{pengiriman,source_identity,snapshot,pesanan,pelanggan,nama}'
    ELSE coalesce(i.snapshot#>>'{pelanggan,nama}',f.snapshot#>>'{pelanggan,nama}')END,'Nama pelanggan sumber belum tersedia')customer_label,
   coalesce(CASE WHEN h.pengiriman46_versi_id IS NOT NULL THEN sj.nomor ELSE e.snapshot#>>'{tagihan,nomor}'END,'Dokumen sumber')source_number
  FROM latest e JOIN lajur.akar_penjualan47 a ON(a.perusahaan_id,a.id)=(e.perusahaan_id,e.akar_id)
  JOIN lajur.retur_penjualan47 h ON(h.perusahaan_id,h.peristiwa_id)=(e.perusahaan_id,e.id)
  LEFT JOIN lajur.pengiriman46 sj ON(sj.perusahaan_id,sj.id)=(e.perusahaan_id,(e.payload#>>'{source,document_id}')::uuid)
  LEFT JOIN lajur.peristiwa_penjualan47 i ON(i.perusahaan_id,i.id,i.jenis)=(e.perusahaan_id,(e.snapshot#>>'{tagihan,peristiwa_id}')::uuid,'tagihan')
  LEFT JOIN lajur.faktur_barang_stok f ON(f.perusahaan_id,f.id)=(e.perusahaan_id,(e.snapshot#>>'{tagihan,id}')::uuid)),
 filtered AS MATERIALIZED(SELECT * FROM metadata m WHERE strpos(lower(m.nomor||' '||m.customer_label),lower(p_q))>0
  AND(p_status IS NULL OR(p_status='deleted')=(m.aksi IN('hapus','balik')))),
 selected AS(SELECT * FROM filtered ORDER BY tanggal DESC,nomor DESC,akar_id LIMIT p_size OFFSET((p_page-1)::bigint*p_size))
 SELECT jsonb_build_object('items',coalesce((SELECT jsonb_agg(jsonb_build_object('document_id',m.akar_id,'event_id',m.id,'revision',m.revisi,
  'number',m.nomor,'date',m.tanggal,'customer',jsonb_build_object('value',m.pelanggan_id,'label',m.customer_label),
  'total_minor',m.total_minor::text,'status',CASE WHEN m.aksi IN('hapus','balik')THEN'deleted'ELSE'active'END,
  'origin',CASE WHEN m.pengiriman46_versi_id IS NULL THEN'invoice'ELSE'unbilled_delivery'END,'source_number',m.source_number,
  'detail_path',CASE WHEN m.pengiriman46_versi_id IS NULL THEN'/penjualan/barang/retur/'ELSE'/penjualan/retur/dokumen/'END||m.akar_id::text)
  ORDER BY m.tanggal DESC,m.nomor DESC,m.akar_id)FROM selected m),'[]'),
  'pagination',jsonb_build_object('page',p_page,'per_page',p_size,'total',(SELECT count(*)FROM filtered),'more',p_page::bigint*p_size<(SELECT count(*)FROM filtered)))
$listapi74$;
REVOKE ALL ON FUNCTION lajur._daftar_retur_api74(uuid,text,text,integer,integer)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._riwayat_retur_api74(t uuid,p_akar uuid,p_page integer,p_size integer)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $historyapi74$
DECLARE rows jsonb;total bigint;
BEGIN
 IF NOT EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,p_akar,'retur'))THEN
  RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Retur tidak tersedia pada perusahaan ini';END IF;
 SELECT count(*)INTO total FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis)=(t,p_akar,'retur');
 SELECT coalesce(jsonb_agg(jsonb_build_object('event_id',e.id,'revision',e.revisi,
  'action',CASE e.aksi WHEN'buat'THEN'create'WHEN'ubah'THEN'update'ELSE'delete'END,'date',e.tanggal,'recorded_at',e.waktu,
  'actor',jsonb_build_object('value',e.pengguna_id,'label',u.email),'reason',coalesce(e.payload#>>'{isian,alasan}',''),
  'journal',coalesce(j.items,'[]'))ORDER BY e.revisi DESC),'[]')INTO rows
 FROM(SELECT * FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis)=(t,p_akar,'retur')ORDER BY revisi DESC LIMIT p_size OFFSET((p_page-1)::bigint*p_size))e
 JOIN lajur.pengguna u ON u.id=e.pengguna_id
 LEFT JOIN LATERAL(SELECT jsonb_agg(jsonb_build_object('id',k.jurnal_id,'number',n.nomor,
  'kind',CASE k.kaki WHEN'balik'THEN'Pembalik'ELSE'Pencatatan'END)ORDER BY k.kaki)items
  FROM lajur.kaki_jurnal_penjualan47 k JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(k.perusahaan_id,k.jurnal_id)
  WHERE(k.perusahaan_id,k.peristiwa_id)=(t,e.id))j ON true;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',p_page,'per_page',p_size,'total',total,'more',p_page::bigint*p_size<total));
END $historyapi74$;
REVOKE ALL ON FUNCTION lajur._riwayat_retur_api74(uuid,uuid,integer,integer)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._baca_retur_api74(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $readapi74$
DECLARE t uuid;id uuid;excluding uuid;selected uuid;q text;status text;page integer;size integer;key text;rows jsonb;total bigint;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 IF p_kind IS NULL OR p_kind NOT IN('documents','document','history','sources','source','choices')
 OR jsonb_typeof(p)IS DISTINCT FROM'object'OR octet_length(p::text)>65536
 OR p-ARRAY['company_id','id','excluding_document','selected','q','status','page','per_page']::text[]<>'{}'
 OR NOT(p?&ARRAY['company_id','q','page','per_page'])THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis pembacaan retur tidak tersedia';END IF;
 FOREACH key IN ARRAY ARRAY['company_id','id','excluding_document','selected']LOOP
  IF p->key IS NOT NULL AND p->key<>'null'::jsonb AND(jsonb_typeof(p->key)<>'string'OR p->>key!~'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pembacaan retur tidak sah';END IF;
 END LOOP;
 IF(p->>'company_id')::uuid IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan pembacaan retur tidak sesuai';END IF;
 IF jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'
 OR p->>'page'!~'^[1-9][0-9]{0,5}$'OR p->>'per_page'NOT IN('10','20','50','100')OR(p->>'page')::integer>100000
 OR jsonb_typeof(p->'q')IS DISTINCT FROM'string'OR length(p->>'q')>160 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih filter dan jumlah per halaman yang sah';END IF;
 id:=(p->>'id')::uuid;excluding:=(p->>'excluding_document')::uuid;selected:=(p->>'selected')::uuid;
 q:=p->>'q';status:=p->>'status';page:=(p->>'page')::integer;size:=(p->>'per_page')::integer;
 IF(p_kind IN('document','history','source'))IS DISTINCT FROM(id IS NOT NULL)
 OR(excluding IS NOT NULL AND p_kind<>'source')OR(selected IS NOT NULL AND p_kind<>'choices')
 OR(status IS NOT NULL AND(p_kind<>'documents'OR status NOT IN('active','deleted')))
 OR(q<>''AND p_kind NOT IN('documents','sources','choices'))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter tidak sesuai pembacaan retur';END IF;
 CASE p_kind
 WHEN'documents'THEN RETURN lajur._daftar_retur_api74(t,q,status,page,size);
 WHEN'document'THEN RETURN lajur._detail_retur_api74(t,id);
 WHEN'history'THEN RETURN lajur._riwayat_retur_api74(t,id,page,size);
 WHEN'sources'THEN RETURN lajur._daftar_sumber_retur_api74(t,q,page,size);
 WHEN'source'THEN RETURN lajur._sumber_retur_api74(t,id,NULL,excluding);
 WHEN'choices'THEN
  SELECT count(*)INTO total FROM lajur.gudang g WHERE g.perusahaan_id=t AND(g.aktif OR g.id=selected)
   AND strpos(lower(g.kode||' '||g.nama),lower(q))>0;
  SELECT coalesce(jsonb_agg(jsonb_build_object('value',g.id,'label',g.kode||' · '||g.nama)ORDER BY lower(g.nama),g.id),'[]')INTO rows
   FROM(SELECT g.id,g.kode,g.nama FROM lajur.gudang g WHERE g.perusahaan_id=t AND(g.aktif OR g.id=selected)
    AND strpos(lower(g.kode||' '||g.nama),lower(q))>0 ORDER BY lower(g.nama),g.id LIMIT size OFFSET((page-1)::bigint*size))g;
  RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page,'per_page',size,'total',total,'more',page::bigint*size<total));
 END CASE;
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis pembacaan retur tidak tersedia';
END $readapi74$;
REVOKE ALL ON FUNCTION lajur._baca_retur_api74(text,jsonb)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
