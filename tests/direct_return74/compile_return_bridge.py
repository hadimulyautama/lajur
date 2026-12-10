"""Exact73 body transforms; not a production installer or QA claim."""
from pathlib import Path
import json,hashlib,re
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
capture=Q/'SOURCE73-FUNCTIONS.json'
assert hashlib.sha256(capture.read_bytes()).hexdigest()=='56181c4e17739605c85875c48c0e397c223dcb729558a338d5c49e5310da09b4'
rows=json.loads(capture.read_text())['functions'];changes=[]
def get(name):return next(x for x in rows if x['signature'].startswith('lajur.'+name+'('))
def edit(name,fn):
 x=get(name);s=fn(x['source']);assert s!=x['source'];changes.append(dict(signature=x['signature'],old=x['source'],new=s,old_sha256=hashlib.sha256(x['source'].encode()).hexdigest()))
def sub(s,a,b):
 assert s.count(a)==1,(a[:100],s.count(a));return s.replace(a,b)

def parser(s):
 s=sub(s,"OR src->>'kind'IS DISTINCT FROM expected OR jsonb_typeof(src->'revision')IS DISTINCT FROM'number'", "OR NOT(src->>'kind'=expected OR(kind='return'AND src->>'kind'='direct_invoice')) OR jsonb_typeof(src->'revision')IS DISTINCT FROM'number'")
 a="IF(SELECT count(DISTINCT x)FROM unnest(ARRAY[p->>'request_id',p->>'event_id',p->>'document_id',src->>'document_id',src->>'version_id'])x)<>5 THEN"
 b="""IF(SELECT count(DISTINCT x)FROM unnest(ARRAY[p->>'request_id',p->>'event_id',p->>'document_id',src->>'document_id',src->>'version_id'])x)
 <>(CASE WHEN src->>'kind'='direct_invoice'AND(src->>'revision')::integer=1 AND src->>'document_id'=src->>'version_id'THEN 4 ELSE 5 END)
 OR EXISTS(SELECT FROM unnest(ARRAY[p->>'request_id',p->>'event_id',p->>'document_id'])x WHERE x IN(src->>'document_id',src->>'version_id')) THEN"""
 return sub(s,a,b)
edit('_perintah_penyelesaian69',parser)
def resolver(s):
 return sub(s,"BEGIN\n IF kind='invoice'THEN", "BEGIN\n IF kind='return'AND src->>'kind'='direct_invoice'THEN RETURN lajur._sumber_retur_stok74(t,src);END IF;\n IF kind='invoice'THEN")
edit('_sumber_penyelesaian69',resolver)
def locking(s):
 s=sub(s,"PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||po::text,0));", """IF src->>'source_kind'='direct_invoice'THEN
  -- Same supplier invoice mutex as26, before document/master/stock locks.
  PERFORM pg_advisory_xact_lock(7146093,hashtext(t::text||'/'||(src->'supplier'->>'id')||'/'||lower(btrim(src->'source_snapshot'->>'nomor_faktur'))));
 ELSIF po IS NOT NULL THEN
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||po::text,0));
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber tidak memiliki strategi kunci yang sah';END IF;""")
 s=sub(s,"CASE WHEN p->>'action'='create'THEN ARRAY[]::uuid[]ELSE ARRAY[doc]END);", "(CASE WHEN p->>'action'='create'THEN ARRAY[]::uuid[]ELSE ARRAY[doc]END)||CASE WHEN src->>'source_kind'='direct_invoice'THEN ARRAY[(src->>'native_stock_version_id')::uuid,(src->>'native_root_id')::uuid]ELSE ARRAY[]::uuid[]END);")
 s=sub(s,"UNION SELECT x->>'inventory_account'FROM jsonb_array_elements(src->'items')x WHERE p->>'kind'='return'", "UNION SELECT x->>'inventory_account'FROM jsonb_array_elements(src->'items')x WHERE p->>'kind'='return'\n  UNION SELECT x->>'input_vat_account'FROM jsonb_array_elements(src->'items')x WHERE p->>'kind'='return'")
 return s
edit('_kunci_penyelesaian69',locking)
def snapshot(s):
 s=sub(s,'DECLARE p jsonb:=',"DECLARE direct74 boolean;tax_value74 bigint:=0;used_tax74 numeric;vat_total74 numeric:=0;p jsonb:=")
 s=sub(s,"src:=lajur._sumber_penyelesaian69(t,p);", "src:=lajur._sumber_penyelesaian69(t,p);direct74:=p->'source'->>'kind'='direct_invoice';")
 a="value:=lajur._alokasi_sumber69((source_line->>'quantity')::numeric,(source_line->>'value_minor')::bigint,used_q,used_v::bigint,quantity);"
 b="""tax_value74:=0;
   IF direct74 THEN
    SELECT coalesce(sum((i.snapshot->>'input_vat_minor')::bigint),0)INTO used_tax74
    FROM lajur.dokumen_penyelesaian69 h JOIN LATERAL(SELECT * FROM lajur.versi_penyelesaian69 v
      WHERE(v.perusahaan_id,v.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY v.revisi DESC LIMIT 1)v ON v.status='aktif'
    JOIN lajur.item_penyelesaian69 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(v.perusahaan_id,v.dokumen_id,v.revisi)
    WHERE(h.perusahaan_id,h.sumber_id,h.sumber_versi,h.jenis)=(t,(p->'source'->>'document_id')::uuid,(p->'source'->>'version_id')::uuid,'return')
     AND h.id<>doc AND i.baris_pesanan=line_id;
    IF used_q>=(source_line->>'quantity')::numeric OR used_v>(source_line->>'value_minor')::bigint
     OR used_tax74>(source_line->>'input_vat_minor')::bigint THEN
      RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sisa sumber retur tidak cukup';END IF;
    value:=lajur._alokasi_biaya29((source_line->>'quantity')::numeric-used_q,(source_line->>'value_minor')::numeric-used_v,quantity)::bigint;
    tax_value74:=lajur._alokasi_biaya29((source_line->>'quantity')::numeric-used_q,(source_line->>'input_vat_minor')::numeric-used_tax74,quantity)::bigint;
   ELSE
    value:=lajur._alokasi_sumber69((source_line->>'quantity')::numeric,(source_line->>'value_minor')::bigint,used_q,used_v::bigint,quantity);
   END IF;"""
 s=sub(s,a,b)
 s=sub(s,"total:=total+value;", """IF direct74 THEN
    rows:=jsonb_set(rows,ARRAY[(jsonb_array_length(rows)-1)::text],(rows->(jsonb_array_length(rows)-1))||jsonb_build_object(
     'input_vat_minor',tax_value74::text,'credit_minor',(value+tax_value74)::text,'input_vat_before',used_tax74::text));
   END IF;
   total:=total+value+tax_value74;vat_total74:=vat_total74+tax_value74;""")
 a="IF total>0 THEN lines:=jsonb_build_array(jsonb_build_object('account',account.kode,'debit_minor',total::text,'credit_minor','0'))||lines;END IF;"
 b="""IF direct74 THEN
    SELECT lines||coalesce(jsonb_agg(jsonb_build_object('account',z.account_code,'debit_minor','0','credit_minor',z.amount::text)ORDER BY z.account_code),'[]')INTO lines
    FROM(SELECT x->>'input_vat_account'account_code,sum((x->>'input_vat_minor')::bigint)::bigint amount
     FROM jsonb_array_elements(rows)x WHERE x->>'input_vat_account'IS NOT NULL GROUP BY x->>'input_vat_account'
     HAVING sum((x->>'input_vat_minor')::bigint)>0)z;
   END IF;
   IF total>0 THEN lines:=jsonb_build_array(jsonb_build_object('account',account.kode,'debit_minor',total::text,'credit_minor','0'))||lines;END IF;"""
 s=sub(s,a,b)
 s=sub(s,"'total_minor',total::text,'valuation'", "'total_minor',total::text,'input_vat_minor',CASE WHEN direct74 THEN vat_total74::text END,'inventory_minor',CASE WHEN direct74 THEN(total-vat_total74)::text END,'valuation'")
 return s
edit('_snapshot_penyelesaian_inti69_70',snapshot)
def writer(s):
 start=s.index(' SELECT * INTO h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,doc);',s.index("input:=s->'input';"))
 end=s.index(' INSERT INTO lajur.versi_penyelesaian69(',start)
 s=s[:start]+" number:=lajur._header_penyelesaian74(t,doc,p,src,(s->>'date')::date);\n"+s[end:]
 a="(row->>'quantity')::numeric,(row->>'base_quantity')::numeric,(row->>'value_minor')::bigint,row->>'inventory_account',row);"
 b=a+"""
  IF p->'source'->>'kind'='direct_invoice'THEN
   INSERT INTO lajur.asal_baris_retur74(perusahaan_id,dokumen_id,revisi,baris_sumber,tagihan_id,urutan_sumber)
    VALUES(t,doc,(p->>'revision')::integer+1,(row->>'order_item_id')::uuid,
     (src->>'invoice_registry_id')::uuid,(row->>'source_ordinal')::smallint);
  END IF;"""
 return sub(s,a,b)
edit('simpan_penyelesaian_pembelian69',writer)
def preview(s):
 s=sub(s,"'remaining_after',i->>'remaining_after','value_minor',i->>'value_minor'", "'remaining_after',i->>'remaining_after','value_minor',i->>'value_minor','input_vat_minor',i->>'input_vat_minor','credit_minor',i->>'credit_minor'")
 return sub(s,"'journal',lines,'message'", "'inventory_minor',s->>'inventory_minor','input_vat_minor',s->>'input_vat_minor','journal',lines,'message'")
edit('pratinjau_penyelesaian_pembelian69',preview)
def guard(s):
 a='IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;'
 return sub(s,a,a+"""
 IF EXISTS(SELECT FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,sumber_tagihan65)=(t,s.id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan memiliki riwayat retur; tangani dokumen terkait lebih dahulu';END IF;""")
edit('_snapshot_balik_pembelian26',guard)
def proof(s):
 s=sub(s,"ELSIF TG_TABLE_NAME='item_penyelesaian69'THEN", "ELSIF TG_TABLE_NAME IN('item_penyelesaian69','asal_baris_retur74')THEN")
 s=sub(s,"SELECT sum(i.nilai_minor)FROM lajur.item_penyelesaian69 i", "SELECT sum(CASE WHEN h.sumber_tagihan65 IS NOT NULL THEN (i.snapshot->>'credit_minor')::bigint ELSE i.nilai_minor END)FROM lajur.item_penyelesaian69 i")
 anchor="IF h.jenis<>'refund'AND coalesce("
 addition="""IF h.sumber_tagihan65 IS NOT NULL THEN
  IF h.jenis<>'return'OR v.payload->'source'->>'kind'<>'direct_invoice'
   OR h.sumber_tagihan65<>h.sumber_versi THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Ikatan registry retur berbeda';END IF;
  expected:=lajur._sumber_retur_stok74(t,v.payload->'source');
  IF expected IS DISTINCT FROM v.snapshot->'source'OR NOT EXISTS(SELECT FROM lajur.asal_baris_retur74 m
   WHERE(m.perusahaan_id,m.dokumen_id,m.revisi)=(t,h.id,v.revisi))OR EXISTS(
    SELECT FROM lajur.item_penyelesaian69 i LEFT JOIN lajur.asal_baris_retur74 m
    ON(m.perusahaan_id,m.dokumen_id,m.revisi,m.baris_sumber)=(i.perusahaan_id,i.dokumen_id,i.revisi,i.baris_pesanan)
    WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,h.id,v.revisi)
    AND(m.tagihan_id IS DISTINCT FROM h.sumber_tagihan65 OR m.urutan_sumber IS DISTINCT FROM(i.snapshot->>'source_ordinal')::smallint
     OR NOT(i.snapshot?&ARRAY['input_vat_minor','credit_minor','input_vat_before','source_ordinal'])
     OR i.snapshot->>'input_vat_minor'IS NULL OR i.snapshot->>'credit_minor'IS NULL
     OR(i.snapshot->>'input_vat_minor')::bigint<0
     OR(i.snapshot->>'credit_minor')::bigint IS DISTINCT FROM i.nilai_minor+(i.snapshot->>'input_vat_minor')::bigint))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Provenance atau komponen retur tidak lengkap';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(expected->'items')source_line CROSS JOIN LATERAL(
   SELECT coalesce(sum(i.jumlah),0)q,coalesce(sum(i.nilai_minor),0)cost,
    coalesce(sum((i.snapshot->>'input_vat_minor')::bigint),0)vat
   FROM lajur.dokumen_penyelesaian69 related JOIN LATERAL(SELECT *FROM lajur.versi_penyelesaian69 leaf
    WHERE(leaf.perusahaan_id,leaf.dokumen_id)=(related.perusahaan_id,related.id)ORDER BY leaf.revisi DESC LIMIT 1)leaf ON leaf.status='aktif'
   JOIN lajur.item_penyelesaian69 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(leaf.perusahaan_id,leaf.dokumen_id,leaf.revisi)
   WHERE(related.perusahaan_id,related.sumber_tagihan65,related.jenis)=(t,h.sumber_tagihan65,'return')
    AND i.baris_pesanan=(source_line->>'order_item_id')::uuid)used
   WHERE used.q>(source_line->>'quantity')::numeric OR used.cost>(source_line->>'value_minor')::bigint
    OR used.vat>(source_line->>'input_vat_minor')::bigint)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi retur melampaui kuantitas atau komponen sumber';END IF;
 ELSE
  IF EXISTS(SELECT FROM lajur.asal_baris_retur74 WHERE(perusahaan_id,dokumen_id,revisi)=(t,h.id,v.revisi))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Provenance stok langsung tidak boleh dipakai sumber lain';END IF;
 END IF;
 """
 return sub(s,anchor,addition+anchor)
edit('jaga_bukti_penyelesaian69',proof)

def source_reader(s):
 s=sub(s,'DECLARE source_kind text;', 'DECLARE native74 lajur.pembelian_barang_stok%ROWTYPE;used_tax74 numeric;source_kind text;')
 s=sub(s,"src:=v.snapshot->'source';pinned:=v.payload->'source';version_id", "src:=v.snapshot->'source';pinned:=v.payload->'source';source_kind:=pinned->>'kind';version_id")
 a=""" ELSE
  SELECT z.*INTO STRICT v FROM lajur.versi_penyelesaian69 z
   WHERE(z.perusahaan_id,z.dokumen_id)=(t,doc)ORDER BY z.revisi DESC LIMIT 1;
  version_id:=v.id;revision:=v.revisi;
 END IF;"""
 b=""" ELSE
  IF target='return'THEN
   SELECT z.*INTO native74 FROM lajur.pembelian_barang_stok z
   WHERE z.perusahaan_id=t AND(z.id=doc OR z.akar_id=doc)AND z.jenis='masuk'
   AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,z.id))
   ORDER BY z.versi DESC LIMIT 1;
  END IF;
  IF native74.id IS NOT NULL THEN
   source_kind:='direct_invoice';doc:=native74.akar_id;version_id:=native74.id;revision:=native74.versi;
  ELSE
   SELECT z.*INTO STRICT v FROM lajur.versi_penyelesaian69 z
    WHERE(z.perusahaan_id,z.dokumen_id)=(t,doc)ORDER BY z.revisi DESC LIMIT 1;
   version_id:=v.id;revision:=v.revisi;
  END IF;
 END IF;"""
 s=sub(s,a,b)
 s=sub(s,"SELECT z.*INTO STRICT receipt FROM lajur.versi_penerimaan_barang68 z WHERE(z.perusahaan_id,z.id)=(t,(src->>'receipt_version')::uuid);", "IF src->>'source_kind'IS DISTINCT FROM'direct_invoice'THEN\n  SELECT z.*INTO STRICT receipt FROM lajur.versi_penerimaan_barang68 z WHERE(z.perusahaan_id,z.id)=(t,(src->>'receipt_version')::uuid);\n END IF;")
 s=sub(s,"IF target='invoice'THEN SELECT h.nomor", "IF source_kind='direct_invoice'THEN number:=src->>'source_number';\n ELSIF target='invoice'THEN SELECT h.nomor")
 a="remaining:=(r->>'quantity')::numeric-used_q;available:=available+(r->>'value_minor')::bigint-used_v;"
 b="""used_tax74:=0;
   IF source_kind='direct_invoice'THEN
    SELECT coalesce(sum((i.snapshot->>'input_vat_minor')::bigint),0)INTO used_tax74
    FROM lajur.dokumen_penyelesaian69 h JOIN LATERAL(SELECT * FROM lajur.versi_penyelesaian69 z
     WHERE(z.perusahaan_id,z.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY z.revisi DESC LIMIT 1)z ON z.status='aktif'
    JOIN lajur.item_penyelesaian69 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(z.perusahaan_id,z.dokumen_id,z.revisi)
    WHERE(h.perusahaan_id,h.sumber_id,h.sumber_versi,h.jenis)=(t,doc,version_id,target)
    AND h.id IS DISTINCT FROM exclude_doc AND i.baris_pesanan=(r->>'order_item_id')::uuid;
   END IF;
   remaining:=(r->>'quantity')::numeric-used_q;
   available:=available+(r->>'value_minor')::bigint-used_v+CASE WHEN source_kind='direct_invoice'THEN(r->>'input_vat_minor')::bigint-used_tax74 ELSE 0 END;"""
 s=sub(s,a,b)
 s=sub(s,"'base_unit',r->>'base_unit','quantity',r->>'quantity','remaining',trim_scale(remaining)::text,'value_minor',r->>'value_minor'", """'base_unit',r->>'base_unit','quantity',r->>'quantity','remaining',trim_scale(remaining)::text,'value_minor',r->>'value_minor',
    'tax',CASE WHEN r->'tax_snapshot'IS NOT NULL AND r->'tax_snapshot'<>'null'::jsonb THEN jsonb_build_object(
     'treatment',r->'source_snapshot'->>'kredit_ppn','label',r->'tax_snapshot'->>'nama','rate',r->'tax_snapshot'->>'tarif',
     'net_minor',r->'source_snapshot'->>'nilai_dasar','vat_minor',r->'source_snapshot'->>'ppn',
     'gross_minor',r->'source_snapshot'->>'bruto','reference',r->'tax_snapshot'->>'referensi_bukti')END""")
 s=sub(s,"'warehouse',jsonb_build_object('value',receipt.gudang_id,'label',concat_ws(' · ',receipt.snapshot->'warehouse'->>'kode',receipt.snapshot->'warehouse'->>'nama')),\n  'received_on',receipt.tanggal_fisik,'recognized_on',receipt.tanggal_kendali", """'warehouse',CASE WHEN src->>'source_kind'='direct_invoice'THEN jsonb_build_object('value',src->'warehouse'->>'id',
   'label',concat_ws(' · ',src->'warehouse'->>'kode',src->'warehouse'->>'nama'))ELSE jsonb_build_object('value',receipt.gudang_id,'label',concat_ws(' · ',receipt.snapshot->'warehouse'->>'kode',receipt.snapshot->'warehouse'->>'nama'))END,
  'received_on',CASE WHEN src->>'source_kind'='direct_invoice'THEN(src->'source_snapshot'->>'tanggal')::date ELSE receipt.tanggal_fisik END,
  'recognized_on',CASE WHEN src->>'source_kind'='direct_invoice'THEN(src->'source_snapshot'->>'tanggal')::date ELSE receipt.tanggal_kendali END""")
 return s
edit('_baca_sumber_penyelesaian69',source_reader)
def summary(s):
 return sub(s,"'origin','receipt','detail_path'", "'origin',CASE WHEN v.snapshot->'source'->>'source_kind'='direct_invoice'THEN'direct'ELSE'receipt'END,'detail_path'")
edit('_ringkasan_penyelesaian_inti69_70',summary)
def choices(s):
 a="""WHERE z.status='aktif'AND root_doc.jenis=CASE kind WHEN'return'THEN'invoice'ELSE'return'END
     AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.snapshot->'source'->'supplier'->>'nama','')))>0)"""
 b="""WHERE z.status='aktif'AND root_doc.jenis=CASE kind WHEN'return'THEN'invoice'ELSE'return'END
     AND position(lower(q)IN lower(root_doc.nomor||' '||coalesce(z.snapshot->'source'->'supplier'->>'nama','')))>0
    UNION ALL SELECT native.akar_id,native.tanggal,native.nomor FROM lajur.pembelian_barang_stok native
     WHERE native.perusahaan_id=t AND kind='return'AND native.jenis='masuk'
     AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok inverse WHERE(inverse.perusahaan_id,inverse.asal_id)=(t,native.id))
     AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok newer WHERE(newer.perusahaan_id,newer.akar_id)=(t,native.akar_id)AND newer.jenis='masuk'AND newer.versi>native.versi)
     AND position(lower(q)IN lower(native.nomor||' '||native.nomor_faktur||' '||coalesce(native.snapshot->'pemasok'->>'nama','')))>0)"""
 assert s.count(a)==2,s.count(a);return s.replace(a,b)
edit('baca_penyelesaian_pembelian69',choices)

def lot_pin(s):
 a="WHEN'purchase_return'THEN names:=ARRAY['dokumen_penyelesaian69','versi_penyelesaian69','item_penyelesaian69','leg_penyelesaian69'];functions:=ARRAY['simpan_penyelesaian_pembelian69','jaga_bukti_penyelesaian69','_valuasi_retur69'];"
 b="WHEN'purchase_return'THEN names:=ARRAY['dokumen_penyelesaian69','versi_penyelesaian69','item_penyelesaian69','leg_penyelesaian69','asal_baris_retur74','tagihan_pembelian65','pembelian_barang_stok','item_pembelian_barang_stok'];functions:=ARRAY['simpan_penyelesaian_pembelian69','jaga_bukti_penyelesaian69','_valuasi_retur69','_header_penyelesaian74','_id_baris_retur74','_sumber_retur_stok74','_komponen_pajak74','_kunci_penyelesaian69','_perintah_penyelesaian69','_snapshot_penyelesaian69','_snapshot_penyelesaian_inti69_70','_sumber_penyelesaian69','_jurnal_penyelesaian69'];"
 return sub(s,a,b)
edit('_pin_sumber_lot72',lot_pin)

attributes=Q/'RETURN73-ATTRIBUTES.json'
assert hashlib.sha256(attributes.read_bytes()).hexdigest()=='32d03243f30de7312e339372079c61f794d18093713d3d84d710b1978d210fde'
attribute_rows=json.loads(attributes.read_text())
ignored=['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl','prosrc']
for c in changes:
 row=attribute_rows[c['signature']];attrs=row['attributes'];assert attrs['proallargtypes']is None
 c['semantic_attributes']={k:v for k,v in attrs.items()if k not in ignored}
 c['semantic_attributes']['proacl']=sorted(attrs['proacl']if attrs['proacl']is not None else ['lajur_pilot_owner=X/lajur_pilot_owner','=X/lajur_pilot_owner'])
 c.update(owner=row['owner'],language=row['language'],result=row['result'])
payload=json.dumps(changes,ensure_ascii=False)
assert '$payload_return74$'not in payload
sql="""-- Exact73 source bridge; private fragments, not a standalone installer.
SET LOCAL ROLE lajur_pilot_owner;
DO $bridge_return74$
DECLARE c jsonb;before_attrs jsonb;after_attrs jsonb;semantic_attrs jsonb;source text;definition text;f oid;
BEGIN
 FOR c IN SELECT * FROM jsonb_array_elements($payload_return74$PAYLOAD$payload_return74$::jsonb)LOOP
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
CREATE CONSTRAINT TRIGGER bukti_penyelesaian74 AFTER INSERT ON lajur.asal_baris_retur74
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_bukti_penyelesaian69();
""".replace('PAYLOAD',payload)
p=W/'backend/migrations/0074_purchase_return_bridge.sql';p.write_text(sql)
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_DB_QA',functions=len(changes),sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
