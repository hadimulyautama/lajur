"""Exact-common74 composition for asset preview. Writer stays fail-closed until
stop/register/proof integration is complete. No GRANT or runtime observation.
"""
from pathlib import Path
import hashlib,json
W=Path(__file__).resolve().parents[2];base=W/'backend/migrations/0074_purchase_return_bridge.sql';parts=base.read_text().split('$payload_return74$');rows=json.loads(parts[1]);changes=[]
def sub(s,a,b):assert s.count(a)==1,(a[:100],s.count(a));return s.replace(a,b)
def edit(name,fn):
 r=next(x for x in rows if x['signature'].startswith('lajur.'+name+'('));c={k:v for k,v in r.items()if k not in['old','new','old_sha256']};c.update(old=r['new'],new=fn(r['new']),old_sha256=hashlib.sha256(r['new'].encode()).hexdigest());changes.append(c)
def parser(s):
 s=sub(s,"kind='return'AND src->>'kind'='direct_invoice'", "kind='return'AND src->>'kind'IN('direct_invoice','asset_invoice')")
 a="OR input-ARRAY['kind','returned_on','vendor_credit_account','reference','items']::text[]<>'{}'::jsonb"
 b="OR input-(ARRAY['kind','returned_on','vendor_credit_account','reference','items']||CASE WHEN src->>'kind'='asset_invoice'THEN ARRAY['gain_account','credit_confirmed']ELSE ARRAY[]::text[]END)::text[]<>'{}'::jsonb"
 s=sub(s,a,b)
 a="  PERFORM lajur._teks_penerimaan68(input->>'vendor_credit_account',64,true);"
 b=a+"""
  IF src->>'kind'='asset_invoice'THEN
   IF jsonb_typeof(input->'gain_account')IS DISTINCT FROM'string'
    OR input->>'credit_confirmed'IS DISTINCT FROM'sesuai_nilai_unit'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konfirmasi kredit penuh sesuai unit sumber dan akun selisih diperlukan';END IF;
   PERFORM lajur._teks_penerimaan68(input->>'gain_account',64,false),lajur._teks_penerimaan68(input->>'reference',240,true);
  END IF;"""
 return sub(s,a,b)
edit('_perintah_penyelesaian69',parser)
def snapshot(s):
 s=sub(s,'DECLARE direct74 boolean;', 'DECLARE asset74 boolean;direct74 boolean;')
 s=sub(s,"direct74:=p->'source'->>'kind'='direct_invoice';", "direct74:=p->'source'->>'kind'='direct_invoice';asset74:=p->'source'->>'kind'='asset_invoice';")
 a="   tax_value74:=0;\n   IF direct74 THEN"
 b="""   IF asset74 THEN
    IF quantity<>1 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih identitas aset utuh, jumlah harus 1';END IF;
    SELECT count(*),coalesce(sum((i.snapshot->>'value_minor')::bigint),0)INTO used_q,used_v
     FROM lajur.dokumen_penyelesaian69 h JOIN LATERAL(SELECT *FROM lajur.versi_penyelesaian69 latest
      WHERE(latest.perusahaan_id,latest.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY latest.revisi DESC LIMIT 1)latest ON latest.status='aktif'
     JOIN lajur.item_retur_aset74 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(latest.perusahaan_id,latest.dokumen_id,latest.revisi)
     WHERE(h.perusahaan_id,h.sumber_id,h.sumber_versi,h.jenis)=(t,(p->'source'->>'document_id')::uuid,(p->'source'->>'version_id')::uuid,'return')
      AND h.id<>doc AND i.unit_id=line_id;
    IF used_q<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit aset sudah diretur pada dokumen lain';END IF;
   END IF;
   tax_value74:=0;
   IF direct74 THEN"""
 s=sub(s,a,b)
 a="""   ELSE
    value:=lajur._alokasi_sumber69((source_line->>'quantity')::numeric,(source_line->>'value_minor')::bigint,used_q,used_v::bigint,quantity);
   END IF;"""
 b="""   ELSIF asset74 THEN
    value:=(source_line->>'value_minor')::bigint;tax_value74:=(source_line->>'input_vat_minor')::bigint;
   ELSE
    value:=lajur._alokasi_sumber69((source_line->>'quantity')::numeric,(source_line->>'value_minor')::bigint,used_q,used_v::bigint,quantity);
   END IF;"""
 s=sub(s,a,b)
 s=sub(s,"base_quantity:=lajur.konversi_jumlah_stok26(quantity,(source_line->>'ratio_source')::numeric,(source_line->>'ratio_base')::numeric);", "base_quantity:=CASE WHEN asset74 THEN 1 ELSE lajur.konversi_jumlah_stok26(quantity,(source_line->>'ratio_source')::numeric,(source_line->>'ratio_base')::numeric)END;")
 s=sub(s,"   IF direct74 THEN\n    rows:=jsonb_set", "   IF direct74 OR asset74 THEN\n    rows:=jsonb_set")
 a="   valuation:=lajur._valuasi_retur69(t,day,rows,oldleg.id);rows:=valuation->'items';"
 b="""   IF asset74 THEN
    valuation:=lajur._valuasi_retur_aset74(t,day,rows,account.kode,input->>'gain_account',p->>'action');
   ELSE valuation:=lajur._valuasi_retur69(t,day,rows,oldleg.id);END IF;
   rows:=valuation->'items';"""
 s=sub(s,a,b);start=s.index("   SELECT coalesce(jsonb_agg(jsonb_build_object('account',z.account_code",s.index(b));tail="   IF total>0 THEN lines:=jsonb_build_array(jsonb_build_object('account',account.kode,'debit_minor',total::text,'credit_minor','0'))||lines;END IF;";end=s.index(tail,start)+len(tail)
 s=s[:start]+"   IF asset74 THEN lines:=valuation->'journal';ELSE\n"+s[start:end]+"\n   END IF;"+s[end:]
 s=sub(s,"'total_minor',total::text,'input_vat_minor'", "'total_minor',total::text,'effect_kind',CASE WHEN asset74 THEN'asset'ELSE'inventory'END,'asset_cost_minor',CASE WHEN asset74 THEN valuation->>'asset_cost_minor'END,'accumulated_minor',CASE WHEN asset74 THEN valuation->>'accumulated_minor'END,'carrying_minor',CASE WHEN asset74 THEN valuation->>'carrying_minor'END,'gain_minor',CASE WHEN asset74 THEN valuation->>'gain_minor'END,'input_vat_minor'")
 s=sub(s,"CASE WHEN direct74 THEN vat_total74::text END", "CASE WHEN direct74 OR asset74 THEN vat_total74::text END")
 return s
edit('_snapshot_penyelesaian_inti69_70',snapshot)
def preview(s):
 s=sub(s,"'credit_minor',i->>'credit_minor'", "'credit_minor',i->>'credit_minor','carrying_minor',i->>'carrying_minor','accumulated_minor',i->>'accumulated_minor','gain_minor',i->>'gain_minor'")
 return sub(s,"'inventory_minor',s->>'inventory_minor'", "'effect_kind',s->>'effect_kind','asset_cost_minor',s->>'asset_cost_minor','accumulated_minor',s->>'accumulated_minor','carrying_minor',s->>'carrying_minor','gain_minor',s->>'gain_minor','inventory_minor',s->>'inventory_minor'")
edit('pratinjau_penyelesaian_pembelian69',preview)
def hold(s):
 a=" PERFORM lajur._kunci_penyelesaian69(t,p);"
 b=""" IF p->'source'->>'kind'='asset_invoice'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting retur aset masih menunggu integrasi penghentian, register dan bukti atomik; tidak ada perubahan disimpan';END IF;
"""+a
 return sub(s,a,b)
edit('simpan_penyelesaian_pembelian69',hold)
raw=parts[0]+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+parts[2];raw=raw[:raw.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')];raw=raw.replace('-- Exact73 source bridge; private fragments, not a standalone installer.', '-- Asset preview composition only; canonical writer is explicitly held until the complete asset effect is wired.')
p=W/'backend/migrations/0074_purchase_return_asset_preview.sql';p.write_text(raw);print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_ASSET_PREVIEW_WRITER_HELD',functions=len(changes),sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
