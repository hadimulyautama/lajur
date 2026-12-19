"""Private unsealed AP reader delta for canonical same-parent improvements.
No journal/payment writer, GRANT, data migration or activation on import/compose.
Independent source reference/reseal is mandatory before application wiring.
"""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[2]
SOURCE76='1e341390d08de1c94a4ba12dd664d3ccfdc8c34ef846631fc643f45b653e6bc5'
PUBLIC='lajur.posisi_utang_aset65(date)'
OLD_BODY_SHA='98afc4933b13825b4793fc8a352ec1ae93c51e6f5f9021aa0bc319c5a4a4e609'
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def bodies():
 source=(ROOT/'backend/migrations/0071_supplier_money_readers.sql').read_text()
 m=re.search(r'CREATE OR REPLACE FUNCTION lajur.posisi_utang_aset65\(p_cutoff date\).*?AS \$\$(.*?)\$\$;',source,re.S)
 if not m or sha(m.group(1))!=OLD_BODY_SHA:raise ValueError('Reviewed AP reader source differs')
 old=m.group(1);anchor='  -- Parent allocation uses the original DP; it is not repeated for each unit.\n'
 if old.count(anchor)!=1:raise ValueError('AP union boundary ambiguous')
 # Each improvement allocation owns a distinct canonical child journal. It has
 # NO new asset-unit identity and must not be joined through the new-unit path.
 # A mixed invoice retains both paths without attributing the parent total to
 # every child. Reversal uses its own original-date journal; history is retained.
 extension="""  -- Same-parent improvements own canonical Purchasing journals, not new units.
  SELECT r.module,r.root,a.jurnal_id,a.akun_utang,'akui'
   FROM roots r JOIN lajur.alokasi_perbaikan_pembelian a
    ON(a.perusahaan_id,a.dokumen_id)=(t,r.root)AND r.module='aset'
  UNION ALL
  SELECT r.module,r.root,b.jurnal_id,a.akun_utang,'akui'
   FROM roots r JOIN lajur.alokasi_perbaikan_pembelian a
    ON(a.perusahaan_id,a.dokumen_id)=(t,r.root)AND r.module='aset'
   JOIN lajur.pembalik_perbaikan_pembelian b ON(b.perusahaan_id,b.alokasi_id)=(t,a.id)
  UNION ALL
"""
 return old,old.replace(anchor,extension+anchor,1)
def compose():
 old,new=bodies();payload=json.dumps(dict(signature=PUBLIC,old=old,new=new,before=sha(old),after=sha(new)),sort_keys=True,separators=(',',':'))
 return """-- PRIVATE PROTOTYPE: changes source metadata; do not mount without reseal.
DO $ap119_owner$BEGIN
 IF current_user<>'lajur_pilot_owner'OR NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND mode='ExclusiveLock'
 AND classid=(714602983771::bigint>>32)::oid AND objid=(714602983771::bigint&4294967295)::oid AND objsubid=1)THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Adaptor pembaca utang memerlukan installer kanonis';END IF;
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0076_laporan_periode_aset')IS DISTINCT FROM'"""+SOURCE76+"""'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber76 berbeda';END IF;
END $ap119_owner$;
DO $ap119_reader$DECLARE c jsonb;f oid;s text;d text;a jsonb;observed jsonb;BEGIN
 c:=$ap119_patch$"""+payload+"""$ap119_patch$::jsonb;f:=to_regprocedure(c->>'signature');
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT s,d,a FROM pg_proc p WHERE oid=f;
 IF encode(sha256(convert_to(s,'UTF8')),'hex')IS DISTINCT FROM c->>'before'OR pg_get_userbyid((a->>'proowner')::oid)<>'lajur_pilot_owner'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber pembaca utang berbeda';END IF;
 IF(length(d)-length(replace(d,s,'')))/length(s)<>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Definisi pembaca utang ambigu';END IF;
 EXECUTE replace(d,s,c->>'new');
 SELECT to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT observed FROM pg_proc p WHERE oid=f;
 IF a IS DISTINCT FROM observed OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=f)IS DISTINCT FROM c->>'after'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Atribut pembaca utang berubah';END IF;
END $ap119_reader$;
"""
def manifest():
 old,new=bodies();return dict(status='PRIVATE_UNSEALED_READER_NOT_ACTIVATABLE',source76=SOURCE76,signature=PUBLIC,before_body_sha256=sha(old),after_body_sha256=sha(new),sql_sha256=sha(compose()),writer_changed=False,grant_changed=False,financial_data_changed=False,needs_independent_reference_and_reseal=True)
