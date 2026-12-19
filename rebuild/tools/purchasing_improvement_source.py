"""Private exact-source Purchasing type adapter; emits no registry/installer.

Uses unchanged67 definitions plus the exact68/71 transformations, preserving
all later wrapper entry points (69/70/71/74). Native75 proof remains mandatory.
"""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[2]
def once(s,old,new):
 if s.count(old)!=1:raise ValueError('Purchasing source anchor differs: '+old[:65])
 return s.replace(old,new,1)
def body(fn):return fn.split('AS $$',1)[1][:-3]
def definition(raw,name):
 rows=list(re.finditer(r'(?m)^CREATE (?:OR REPLACE )?FUNCTION lajur\.'+re.escape(name)+r'\(.*?\$\$;',raw,re.S))
 if len(rows)!=1:raise ValueError('Exact source definition required: '+name)
 return rows[0].group()
def predecessors():
 src=(ROOT/'rebuild/migrations/0067_pengadaan_barang_komersial.sql').read_text()
 result={n:body(definition(src,n))for n in ['simpan_dokumen_pembelian65','simpan_keuangan_pembelian65','_snapshot_keuangan_pembelian65','_sumber_tagihan_pembelian65']}
 s=(ROOT/'backend/migrations/0068_penerimaan_barang.sql').read_text()
 start=s.index(" SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_dokumen_pembelian65")
 change=s[start:s.index('END $bridges68$;',start)]
 a=re.search(r'anchor:=\$a\$(.*?)\$a\$;',change,re.S)[1];b=re.search(r'replacement:=\$r\$(.*?)\$r\$\|\|anchor;',change,re.S)[1]+a
 result['simpan_dokumen_pembelian65']=once(result['simpan_dokumen_pembelian65'],a,b)
 s=(ROOT/'backend/migrations/0071_supplier_money_guards.sql').read_text()
 m=re.search(r"\('lajur\._snapshot_keuangan_pembelian65.*?\$a\$(.*?)\$a\$,\$r\$(.*?)\$r\$\)",s,re.S)
 result['_snapshot_keuangan_pembelian65']=once(result['_snapshot_keuangan_pembelian65'],m[1],m[2])
 if hashlib.sha256(result['_snapshot_keuangan_pembelian65'].encode()).hexdigest()!='aa5bb2b6a038ef2dcb0c88035187ef306f4513e1c0d8b503ad46a55a49f13304':raise ValueError('Reviewed71 predecessor differs')
 return result

def patches():
 before=predecessors();after={}
 doc=before['simpan_dokumen_pembelian65']
 # Original raw request remains in the canonical nonce/audit payload. Only the
 # old document parser receives its original fields; the typed target is separate.
 doc=doc.replace('p_raw','raw_doc')
 doc=once(doc,'DECLARE t uuid;','DECLARE raw_doc jsonb:=p_raw-\'tujuan_perbaikan\';t uuid;')
 doc=once(doc,"'isian',raw_doc,'sumber'","'isian',p_raw,'sumber'")
 doc=once(doc,'BEGIN\n PERFORM lajur._kontrak_aset62();',"BEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n PERFORM lajur._kontrak_aset62();")
 doc=once(doc," IF p_aksi='pesan'THEN INSERT INTO lajur.asal_pesanan_pembelian65", " PERFORM lajur._simpan_tujuan_perbaikan65(p_id,p_event,p_rev+1,p_key,a,p_aksi,p_raw,prior.id,p_sumber);\n IF p_aksi='pesan'THEN INSERT INTO lajur.asal_pesanan_pembelian65")
 after['simpan_dokumen_pembelian65']=doc
 snap=before['_snapshot_keuangan_pembelian65']
 # Recognition-only addition: no payment/DP/refund fingerprint is changed.
 tail="ELSE'{}'::jsonb END;\nEND"
 snap=once(snap,tail,"ELSE'{}'::jsonb END||CASE WHEN p_aksi='akui'THEN jsonb_build_object('tujuan_perbaikan',(SELECT coalesce(jsonb_agg(jsonb_build_object('item_id',x.item_id,'asset_id',x.aset_id,'kind',x.jenis_sumber,'policy_reference',x.referensi_kebijakan,'ready_on',x.siap_pada)ORDER BY x.item_id),'[]'::jsonb)FROM lajur.tujuan_perbaikan_pembelian x WHERE(x.perusahaan_id,x.dokumen_id,x.versi_dokumen)=(t,p_doc,v.id)))ELSE'{}'::jsonb END;\nEND")
 # Preview rejects an adopted source before existing payment/reversal rules;
 # the writer's same acquisition lock rechecks dependencies before posting.
 snap=once(snap,"  IF src.jenis='akui'THEN\n", "  IF src.jenis='akui'THEN\n   IF EXISTS(SELECT FROM lajur.alokasi_perbaikan_pembelian x JOIN lajur.klaim_sumber_penyesuaian_aset_kandidat c ON(c.perusahaan_id,c.jurnal_sumber,c.baris_sumber)=(x.perusahaan_id,x.jurnal_id,x.baris_jurnal)WHERE(x.perusahaan_id,x.peristiwa_id)=(t,src.id))THEN\n    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber telah diadopsi; koreksi penyesuaian aset terkait dahulu';END IF;\n")
 after['_snapshot_keuangan_pembelian65']=snap
 writer=before['simpan_keuangan_pembelian65']
 writer=once(writer,'BEGIN\n PERFORM lajur._kontrak_aset62();','BEGIN\n PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);\n PERFORM lajur._kontrak_aset62();')
 # Before account/period row locks, acquire the common company fence and all
 # parent acquisition locks in stable order. No key is added after these locks.
 anchor=' PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;'
 writer=once(writer,anchor,""" IF(p_aksi='akui'AND EXISTS(SELECT FROM lajur.tujuan_perbaikan_pembelian x WHERE(x.perusahaan_id,x.dokumen_id,x.versi_dokumen)=(t,p_doc,v.id)))OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,p_asal)))THEN
  PERFORM lajur._jaga_penyesuaian_aset();
  PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
  FOR asset,acquisition IN SELECT DISTINCT h.aset_id,h.id FROM(
   SELECT x.aset_id FROM lajur.tujuan_perbaikan_pembelian x WHERE p_aksi='akui'AND(x.perusahaan_id,x.dokumen_id,x.versi_dokumen)=(t,p_doc,v.id)
   UNION SELECT x.aset_id FROM lajur.alokasi_perbaikan_pembelian x WHERE p_aksi='balik'AND(x.perusahaan_id,x.peristiwa_id)=(t,p_asal))target
   JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(t,target.aset_id)ORDER BY h.id,h.aset_id LOOP
   PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||acquisition::text,0));
   PERFORM 1 FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id,h.aset_id)=(t,acquisition,asset)FOR UPDATE;
  END LOOP;
 END IF;
"""+anchor)
 anchor='   SELECT * INTO existing FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(t,p_doc,u.id);'
 writer=once(writer,anchor,"""   IF EXISTS(SELECT FROM lajur.tujuan_perbaikan_pembelian x WHERE(x.perusahaan_id,x.dokumen_id,x.revisi_dokumen,x.item_id)=(t,p_doc,u.revisi_dokumen,u.item_id))THEN
    child_event:=md5('lajur/pembelian65/recognition/'||p_event::text||'/'||u.id::text)::uuid;
    child_key:=lajur._kunci_anak_pembelian65(p_key,u.id,'uang');
    actual_sum:=actual_sum+lajur._akui_perbaikan_pembelian65(p_doc,p_event,child_event,child_key,u.id,b,snap);
    CONTINUE;
   END IF;
"""+anchor)
 # Reserve reverse child keys in the original all-keys phase, before any
 # document, acquisition, account or period locks. No independent nonce store.
 key_anchor=" IF cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN"
 writer=once(writer,key_anchor,""" IF p_aksi='balik'AND src.jenis='akui'THEN
  FOR u IN SELECT x.baris_penerimaan FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,p_asal)ORDER BY x.baris_penerimaan LOOP
   keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.baris_penerimaan,'balik'));
  END LOOP;
 END IF;
"""+key_anchor)
 anchor="  IF back_count=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengakuan anak sumber tidak ditemukan';END IF;"
 writer=once(writer,anchor,"""  FOR u IN SELECT x.id,x.baris_penerimaan FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,p_asal)ORDER BY x.baris_penerimaan LOOP
   child_event:=md5('lajur/pembelian65/reverse/'||p_event::text||'/'||u.baris_penerimaan::text)::uuid;
   child_key:=lajur._kunci_anak_pembelian65(p_key,u.baris_penerimaan,'balik');
   PERFORM lajur._balik_perbaikan_pembelian65(p_doc,p_event,child_event,child_key,u.id,snap);
   back_count:=back_count+1;
  END LOOP;
"""+anchor)
 after['simpan_keuangan_pembelian65']=writer
 reader=before['_sumber_tagihan_pembelian65']
 old="(SELECT count(*)FROM lajur.pengakuan_unit_pembelian65 x WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id))"
 reader=once(reader,old,"("+old+"+(SELECT count(*)FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id)))")
 anchor="  SELECT coalesce(sum(x.jumlah),0),encode(sha256"
 reader=once(reader,anchor,"""  IF EXISTS(SELECT FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id))THEN
   IF EXISTS(WITH facts AS MATERIALIZED(SELECT f FROM lajur._fakta_perbaikan_pembelian(p_t,NULL,NULL,NULL,e.id)f)
     SELECT FROM lajur.alokasi_perbaikan_pembelian x LEFT JOIN facts ON facts.f->'source_identity'->>'allocation_id'=x.id::text
     WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id)AND(facts.f IS NULL OR facts.f->'financial_valid'IS DISTINCT FROM'true'::jsonb
       OR facts.f->'active'IS DISTINCT FROM'true'::jsonb OR EXISTS(SELECT FROM lajur.pengakuan_unit_pembelian65 old
       WHERE(old.perusahaan_id,old.peristiwa_id,old.unit_id)=(p_t,e.id,x.baris_penerimaan))))THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi perbaikan dan jurnal sumber tagihan tidak sesuai';END IF;
  END IF;
"""+anchor)
 after['_sumber_tagihan_pembelian65']=reader
 signatures={
 'simpan_dokumen_pembelian65':'lajur.simpan_dokumen_pembelian65(uuid,uuid,uuid,integer,text,text,jsonb,uuid,text)',
 'simpan_keuangan_pembelian65':'lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)',
 '_snapshot_keuangan_pembelian65':'lajur._snapshot_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)',
 # Change the original core, preserving every later stock/receipt/return/payment wrapper.
 '_sumber_tagihan_pembelian65':'lajur._sumber_tagihan_inti68_69(uuid,uuid)'}
 return [dict(signature=signatures[n],before_sha256=hashlib.sha256(before[n].encode()).hexdigest(),after_sha256=hashlib.sha256(after[n].encode()).hexdigest(),old=before[n],new=after[n])for n in before]

def compose():
 data=patches();payload=json.dumps(data,sort_keys=True,separators=(',',':'));tag='$purchasing_improvement$'
 if tag in payload:raise ValueError('Ambiguous source delimiter')
 sql="""-- PRIVATE exact Purchasing type adapter. Not a registry/installer or release seal.
-- Existing OIDs, attributes and ACLs retained. No alternate financial writer.
DO $purchasing_adapter$DECLARE change jsonb;f oid;src text;def text;attrs jsonb;observed jsonb;BEGIN
 IF current_user<>'lajur_pilot_owner'OR NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
 RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Adaptor Pembelian memerlukan installer kanonis eksklusif';END IF;
 FOR change IN SELECT *FROM jsonb_array_elements("""+tag+payload+tag+"""::jsonb)LOOP
  f:=to_regprocedure(change->>'signature');
  SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT src,def,attrs FROM pg_proc p WHERE p.oid=f;
  IF encode(sha256(convert_to(src,'UTF8')),'hex')IS DISTINCT FROM change->>'before_sha256'
  OR pg_get_userbyid((attrs->>'proowner')::oid)<>'lajur_pilot_owner'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber Pembelian schema75 berubah; adaptor tidak dipasang';END IF;
  IF(length(def)-length(replace(def,src,'')))/length(src)<>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi sumber Pembelian ambigu';END IF;
  EXECUTE replace(def,src,change->>'new');
  SELECT to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT observed FROM pg_proc p WHERE p.oid=f;
  IF attrs IS DISTINCT FROM observed OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=f)IS DISTINCT FROM change->>'after_sha256'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='OID, izin atau atribut Pembelian berubah';END IF;
 END LOOP;
END $purchasing_adapter$;
"""
 return dict(status='PRIVATE_UNVERIFIED_NOT_RELEASE_READY',sql=sql,patches=[{k:v for k,v in r.items()if k not in('old','new')}for r in data],remaining=['Native75 source binding and positive financial writer/isolation/retry/race/rollback','Native typed source reversal/dependency proof and return-route fence','Readiness action and closing pending-source wiring','Combined registry/worker fence and compatible rollback'])
