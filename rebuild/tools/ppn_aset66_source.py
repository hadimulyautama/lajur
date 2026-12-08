"""Deterministic purchase-VAT successor; no database access or old migration edits."""
from pathlib import Path
import hashlib,re
from aset64_source import definition,once,body
ROOT=Path(__file__).resolve().parents[1]
VERSION='0066_ppn_pembelian_aset'
PRIOR='aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01'
def source(n):
 p=list((ROOT/'migrations').glob(f'{n:04d}_*.sql'));assert len(p)==1
 if n==65:assert hashlib.sha256(p[0].read_bytes()).hexdigest()==PRIOR
 return p[0].read_text()
def stock():
 fn=definition(source(60),'_snapshot_pembelian60');start=fn.index('   SELECT * INTO m FROM lajur.pajak');end=fn.index("  END IF;\n  gross:=net+vat",start)
 replacement="""   meta:=lajur._pajak_item_pembelian66(t,p_faktur,p_ref,masuk::bigint,i->>'mode_pajak',(i->>'pajak_id')::uuid,i->>'kredit_ppn');
   net:=(meta->>'nilai_dasar')::numeric;vat:=(meta->>'ppn')::numeric;account:=meta->>'akun_pajak';tax:=meta->'data_pajak';
"""
 return fn[:start]+replacement+fn[end:]
def parent_snapshot():
 fn=definition(source(65),'_snapshot_keuangan_pembelian65')
 # Avoid PL/pgSQL record `u` shadowing the relation alias before the unit loop.
 fn=once(fn,'FROM lajur.identitas_unit_pembelian65 u JOIN lajur.rencana_susut_aset_kandidat p ON(p.perusahaan_id,p.aset_id)=(u.perusahaan_id,u.aset_id)WHERE(u.perusahaan_id,u.dokumen_id)=(t,p_doc)',
  'FROM lajur.identitas_unit_pembelian65 identity_unit JOIN lajur.rencana_susut_aset_kandidat p ON(p.perusahaan_id,p.aset_id)=(identity_unit.perusahaan_id,identity_unit.aset_id)WHERE(identity_unit.perusahaan_id,identity_unit.dokumen_id)=(t,p_doc)')
 fn=once(fn,'line_total bigint;line_used bigint;unit_value bigint;',"""tax_contract boolean:=p_data->>'scope_pajak'='ppn_aset66';tax jsonb;tax_items jsonb:='[]';unit_tax jsonb;
 net_total bigint;vat_total bigint;line_gross bigint;net_used bigint;vat_used bigint;unit_net bigint;unit_vat bigint;unit_gross bigint;unit_input bigint;
 qty_used numeric;total_asset bigint:=0;total_vat bigint:=0;total_input bigint:=0;total_net bigint:=0;
 line_total bigint;line_used bigint;unit_value bigint;""")
 needle=" IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN"
 fn=once(fn,needle," IF p_aksi='akui'AND tax_contract THEN allowed:=array_append(allowed,'konfirmasi_ppn');END IF;\n"+needle)
 fn=once(fn,"  IF p_data->>'scope_pajak'<>'tanpa_ppn_biaya_bunga'OR p_data->>'biaya'<>'0'OR p_data->>'bunga'<>'0'T HEN".replace("T HEN","THEN"),"  IF p_data->>'scope_pajak'NOT IN('tanpa_ppn_biaya_bunga','ppn_aset66')OR p_data->>'biaya'<>'0'OR p_data->>'bunga'<>'0'THEN")
 needle="  invoice_day:=(p_data->>'tanggal_tagihan')::date;"
 fn=once(fn,needle,needle+"""
  IF tax_contract AND(invoice_day<>hari OR p_data->>'konfirmasi_ppn'IS DISTINCT FROM'belum_dicatat')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='PPN memerlukan tanggal faktur sama dengan tanggal pengakuan dan konfirmasi belum dibukukan termasuk atas DP/termin; tanggal tidak digeser';END IF;""")
 start=fn.index("   IF price IS NULL OR jsonb_typeof(price)<>'object'")
 end=fn.index('  n:=total;proof:=to_jsonb(r);',start)
 fn=fn[:start]+"""   IF price IS NULL OR jsonb_typeof(price)<>'object'OR NOT(price?&ARRAY['id','harga','akun_aset'])
   OR price-(CASE WHEN tax_contract THEN ARRAY['id','harga','akun_aset','mode_pajak','pajak_id','kredit_ppn']ELSE ARRAY['id','harga','akun_aset']END)::text[]<>'{}'::jsonb
   OR(tax_contract AND NOT(price?&ARRAY['mode_pajak','pajak_id','kredit_ppn']))
   OR EXISTS(SELECT FROM jsonb_each(price)x WHERE jsonb_typeof(x.value)<>'string')OR price->>'harga'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'
   OR(price->>'harga')::numeric>9999999999999.99 OR NOT lajur._akun_aset_nonkas62(t,price->>'akun_aset')OR price->>'akun_aset'=ANY(ARRAY[ap,advance])THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa harga tagihan, akun aset dan pilihan pajak pada setiap baris';END IF;
   line_total:=round((item->>'jumlah')::numeric*(price->>'harga')::numeric*100);line_used:=0;
   IF tax_contract THEN
    IF price->>'mode_pajak'='tanpa_pajak'THEN
     IF price->>'pajak_id'<>''OR price->>'kredit_ppn'<>''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item tanpa PPN tidak membawa katalog atau pencatatan pajak';END IF;
     tax:=jsonb_build_object('nilai_input',line_total,'nilai_dasar',line_total,'ppn',0,'bruto',line_total,'nilai',line_total,'akun_pajak',NULL,'data_pajak',NULL);
    ELSE
     IF price->>'mode_pajak'NOT IN('termasuk','belum_termasuk')OR price->>'kredit_ppn'NOT IN('masukan','aset')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih PPN Masukan atau tambahkan PPN ke nilai aset pada setiap barang';END IF;
     tax:=lajur._pajak_item_pembelian66(t,invoice_day,business,line_total,price->>'mode_pajak',(price->>'pajak_id')::uuid,price->>'kredit_ppn');
     IF tax->>'akun_pajak'IS NOT NULL AND((tax->>'akun_pajak')=ANY(ARRAY[ap,advance])
      OR EXISTS(SELECT FROM jsonb_array_elements(p_data->'item')x WHERE x->>'akun_aset'=tax->>'akun_pajak')
      OR EXISTS(SELECT FROM lajur.profil_akun_aset62 x WHERE x.perusahaan_id=t AND(tax->>'akun_pajak')=ANY(ARRAY[x.akun_aset,x.akun_dp])))THEN
      RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun PPN Masukan harus terpisah dari seluruh akun aset, uang muka dan utang';END IF;
    END IF;
    net_total:=(tax->>'nilai_dasar')::bigint;vat_total:=(tax->>'ppn')::bigint;line_gross:=(tax->>'bruto')::bigint;
    tax_items:=tax_items||jsonb_build_array((tax-'nilai')||jsonb_build_object('id',item->>'id','nama',item->>'nama','harga',price->>'harga','nilai_aset',tax->'nilai','mode_pajak',price->>'mode_pajak','pajak_id',price->>'pajak_id','kredit_ppn',price->>'kredit_ppn'));
    total_asset:=total_asset+(tax->>'nilai')::bigint;total_vat:=total_vat+vat_total;total_net:=total_net+net_total;
    IF price->>'kredit_ppn'='masukan'THEN total_input:=total_input+vat_total;END IF;
    net_used:=0;vat_used:=0;qty_used:=0;
   END IF;
   SELECT id INTO STRICT last_unit FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,item_id)=(t,p_doc,r.revisi,(item->>'id')::uuid)ORDER BY urutan DESC LIMIT 1;
   FOR u IN SELECT * FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,item_id)=(t,p_doc,r.revisi,(item->>'id')::uuid)ORDER BY urutan LOOP
    IF tax_contract THEN
     qty_used:=qty_used+u.jumlah;
     unit_net:=CASE WHEN u.id=last_unit THEN net_total-net_used ELSE round(net_total::numeric*qty_used/(item->>'jumlah')::numeric)-net_used END;
     unit_vat:=CASE WHEN u.id=last_unit THEN vat_total-vat_used ELSE round(vat_total::numeric*qty_used/(item->>'jumlah')::numeric)-vat_used END;
     net_used:=net_used+unit_net;vat_used:=vat_used+unit_vat;unit_gross:=unit_net+unit_vat;
     unit_input:=CASE WHEN price->>'kredit_ppn'='masukan'THEN unit_vat ELSE 0 END;unit_value:=unit_gross-unit_input;
     IF unit_net<0 OR unit_vat<0 OR unit_gross<>unit_value+unit_input THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi pajak unit tidak dapat direkonsiliasi';END IF;
    ELSE unit_value:=CASE WHEN u.id=last_unit THEN line_total-line_used ELSE round(u.jumlah*(price->>'harga')::numeric*100)END;
    END IF;
    IF unit_value<=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Basis unit harus positif; nilai nol tidak dinaikkan otomatis';END IF;
    line_used:=line_used+unit_value;
    unit_tax:=jsonb_build_object('unit',u.id,'item',u.item_id,'jumlah',trim_scale(u.jumlah)::text,'basis',unit_value,'akun_aset',price->>'akun_aset','akun_dp',advance,'akun_utang',ap,'sumber',u.snapshot,'revisi_penerimaan',r.revisi);
    IF tax_contract THEN unit_tax:=unit_tax||jsonb_build_object('bruto',unit_gross,'neto',unit_net,'ppn',unit_vat,'ppn_masukan',unit_input,'akun_pajak',tax->'akun_pajak','data_pajak',tax->'data_pajak','mode_pajak',price->>'mode_pajak','kredit_ppn',price->>'kredit_ppn');END IF;
    unit_basis:=unit_basis||jsonb_build_array(unit_tax);
   END LOOP;
   IF(tax_contract AND(line_used<>(tax->>'nilai')::bigint OR net_used<>net_total OR vat_used<>vat_total))OR(NOT tax_contract AND line_used<>line_total)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi basis unit tidak sama dengan tagihan';END IF;
   total:=total+CASE WHEN tax_contract THEN line_gross ELSE line_total END;
  END LOOP;
"""+fn[end:]
 needle="'kontrak',65);"
 fn=once(fn,needle,"""'kontrak',65)||CASE WHEN tax_contract THEN jsonb_build_object('kontrak_ppn',66,'item_pajak',tax_items,'total_aset',total_asset,'total_ppn',total_vat,'total_dasar',total_net,'total_ppn_masukan',total_input)ELSE'{}'::jsonb END;""")
 return fn

def child_snapshot():
 fn=definition(source(65),'snapshot_nonstok_kandidat');fn=once(fn,'blocked boolean;','blocked boolean;tax_context jsonb;tax_lines jsonb;')
 needle=' IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;'
 fn=once(fn,needle,needle+"""
 IF p_aksi='akui'THEN
  SELECT x.pajak INTO tax_context FROM lajur.konteks_pajak_anak66 x JOIN lajur.konteks_pembelian_anak65 c USING(perusahaan_id,backend,transaksi,perolehan_id)
  JOIN lajur.identitas_unit_pembelian65 u ON(u.perusahaan_id,u.dokumen_id,u.perolehan_id)=(c.perusahaan_id,c.dokumen_id,c.perolehan_id)
  WHERE(x.perusahaan_id,x.backend,x.transaksi,x.perolehan_id,c.aksi)=(t,pg_backend_pid(),txid_current_if_assigned(),p_id,'akui')
   AND u.unit_id=(x.pajak->>'unit')::uuid;
 END IF;""")
 old="IF p_data->>'scope_pajak' IS DISTINCT FROM 'tanpa_ppn_biaya_bunga' OR p_data->>'bunga' IS DISTINCT FROM '0' OR p_data->>'biaya' IS DISTINCT FROM '0' THEN"
 new="IF(p_data->>'scope_pajak'IS DISTINCT FROM'tanpa_ppn_biaya_bunga'AND NOT(p_data->>'scope_pajak'='ppn_aset66'AND tax_context IS NOT NULL))OR p_data->>'bunga'IS DISTINCT FROM'0'OR p_data->>'biaya'IS DISTINCT FROM'0'T HEN".replace('T HEN','THEN');fn=once(fn,old,new)
 needle=" SELECT coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,jumlah,tanggal,payload,snapshot)ORDER BY waktu,id),'[]')INTO history"
 addition=""" IF tax_context IS NOT NULL THEN
  IF p_data->>'scope_pajak'IS DISTINCT FROM'ppn_aset66'OR(tax_context->>'basis')::bigint<>nominal
  OR(tax_context->>'bruto')::bigint<>nominal+(tax_context->>'ppn_masukan')::bigint
  OR(tax_context->>'bruto')::bigint<>(tax_context->>'neto')::bigint+(tax_context->>'ppn')::bigint
  OR(tax_context->>'neto')::bigint<0 OR(tax_context->>'ppn')::bigint<0 OR(tax_context->>'ppn_masukan')::bigint<0
  OR(tax_context->>'akun_aset',tax_context->>'akun_dp',tax_context->>'akun_utang')IS DISTINCT FROM(profile.akun_aset,profile.akun_dp,profile.akun_utang)
  OR(CASE WHEN tax_context->>'kredit_ppn'='masukan'THEN(tax_context->>'neto')::bigint<>nominal OR tax_context->>'ppn_masukan'IS DISTINCT FROM tax_context->>'ppn'
   ELSE(tax_context->>'bruto')::bigint<>nominal OR(tax_context->>'ppn_masukan')::bigint<>0 END)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Context pengakuan pajak unit tidak sesuai sumber dan profil';END IF;
  IF tax_context->>'akun_pajak'IS NOT NULL AND(NOT lajur._akun_masukan_pembelian60(t,tax_context->>'akun_pajak')OR(tax_context->>'akun_pajak')=ANY(ARRAY[profile.akun_aset,profile.akun_dp,profile.akun_utang]))THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun pajak unit harus terpisah dan sah';END IF;
  tax_lines:=jsonb_build_array(jsonb_build_object('akun',debit,'debit',nominal,'kredit',0));
  IF(tax_context->>'ppn_masukan')::bigint>0 THEN tax_lines:=tax_lines||jsonb_build_array(jsonb_build_object('akun',tax_context->>'akun_pajak','debit',(tax_context->>'ppn_masukan')::bigint,'kredit',0));END IF;
  tax_lines:=tax_lines||jsonb_build_array(jsonb_build_object('akun',credit,'debit',0,'kredit',(tax_context->>'bruto')::bigint));
 END IF;
"""
 fn=once(fn,needle,addition+needle)
 old="'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'));"
 new="'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'))||CASE WHEN tax_context IS NOT NULL THEN jsonb_build_object('kontrak_ppn',66,'ppn_unit',tax_context,'baris',tax_lines,'bruto',tax_context->'bruto')ELSE'{}'::jsonb END;"
 return once(fn,old,new)

def child_writer():
 fn=definition(source(65),'simpan_nonstok_kandidat');old="jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'jumlah')::bigint))"
 return once(fn,old,"CASE WHEN p_aksi='akui'AND snap->>'kontrak_ppn'='66'THEN snap->'baris'ELSE "+old+' END')
def profile_writer():
 fn=definition(source(62),'simpan_profil_akun_aset62')
 needle=' SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();'
 return once(fn,needle,needle+"\n PERFORM pg_advisory_xact_lock(hashtextextended('lajur/ppn-aset66/profil/'||t::text,0));")

def parent_writer():
 fn=definition(source(65),'simpan_keuangan_pembelian65')
 context=' SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();'
 fn=once(fn,context,context+"\n IF p_aksi='akui'THEN PERFORM pg_advisory_xact_lock(hashtextextended('lajur/ppn-aset66/profil/'||t::text,0));END IF;")
 needle=' snap:=lajur._snapshot_keuangan_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);'
 fn=once(fn,needle,""" IF p_aksi='akui'AND p_data->>'scope_pajak'='ppn_aset66'THEN
  PERFORM lajur._kunci_pajak_pembelian60(t,(SELECT coalesce(jsonb_agg(x),'[]')FROM jsonb_array_elements(p_data->'item')x WHERE x->>'mode_pajak'IN('termasuk','belum_termasuk')));
 END IF;
"""+needle)
 needle="   INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,acquisition,'akui');"
 fn=once(fn,needle,needle+"\n   IF snap->>'kontrak_ppn'='66'THEN INSERT INTO lajur.konteks_pajak_anak66 VALUES(t,pg_backend_pid(),txid_current(),acquisition,b);END IF;")
 needle="'bukti','Alokasi unit '||child_event::text,'scope_pajak','tanpa_ppn_biaya_bunga'"
 fn=once(fn,needle,"'bukti','Alokasi unit '||child_event::text,'scope_pajak',CASE WHEN snap->>'kontrak_ppn'='66'THEN'ppn_aset66'ELSE'tanpa_ppn_biaya_bunga'END")
 fn=once(fn,"   actual_sum:=actual_sum+(b->>'basis')::bigint;","   actual_sum:=actual_sum+coalesce(b->>'bruto',b->>'basis')::bigint;")
 return fn

def source_invoice():
 fn=definition(source(65),'_sumber_tagihan_pembelian65')
 old="e.jumlah<>(SELECT coalesce(sum(x.basis),0)FROM lajur.pengakuan_unit_pembelian65 x WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id))"
 new="""e.jumlah<>(SELECT coalesce(sum(coalesce(b->>'bruto',b->>'basis')::numeric),0)FROM jsonb_array_elements(e.snapshot->'basis_unit')b)
   OR(SELECT count(*)FROM lajur.pengakuan_unit_pembelian65 x WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id))<>jsonb_array_length(e.snapshot->'basis_unit')
   OR EXISTS(SELECT FROM lajur.pengakuan_unit_pembelian65 x LEFT JOIN lajur.event_nonstok_kandidat c ON(c.perusahaan_id,c.id,c.jenis)=(x.perusahaan_id,x.pengakuan_anak,'akui')
    LEFT JOIN LATERAL(SELECT b FROM jsonb_array_elements(e.snapshot->'basis_unit')b WHERE(b->>'unit')::uuid=x.unit_id)z ON true
    WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id)AND(c.id IS NULL OR z.b IS NULL OR x.basis<>c.jumlah OR x.basis<>(z.b->>'basis')::bigint))"""
 return once(fn,old,new)

def registry():
 rows=[]
 for n in range(4,66):
  p=list((ROOT/'migrations').glob(f'{n:04d}_*.sql'));assert len(p)==1;rows.append("('%s','%s')"%(p[0].stem,hashlib.sha256(p[0].read_bytes()).hexdigest()))
 return """CREATE FUNCTION lajur.registri_ppn_aset66()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0066_ppn_pembelian_aset'AND(SELECT count(*)FROM lajur.migrasi_modul)=63
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES %s),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0066_ppn_pembelian_aset')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_ppn_aset66()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_ppn_aset66()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_pembelian_aset65()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT '%s'::text WHERE lajur.registri_ppn_aset66()IS NOT NULL
$$;
"""%(','.join(rows),PRIOR)
def render():
 names=[('_snapshot_pembelian60',60,stock),('_snapshot_keuangan_pembelian65',65,parent_snapshot),('snapshot_nonstok_kandidat',65,child_snapshot),('simpan_nonstok_kandidat',65,child_writer),('simpan_keuangan_pembelian65',65,parent_writer),('_sumber_tagihan_pembelian65',65,source_invoice),('simpan_profil_akun_aset62',62,profile_writer)]
 signatures=['_snapshot_pembelian60(uuid,uuid,uuid,date,date,date,text,text,text,jsonb,uuid,bigint)','_snapshot_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)','snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)','simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)','simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)','_sumber_tagihan_pembelian65(uuid,uuid)','simpan_profil_akun_aset62(uuid,uuid,integer,jsonb)']
 guards=[]
 for(sig,(name,n,fn))in zip(signatures,names):guards.append("(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.%s'))IS DISTINCT FROM'%s'"%(sig,hashlib.sha256(body(definition(source(n),name)).encode()).hexdigest()))
 pre="""-- Purchase-VAT asset successor66, canonical posting/payment reused. Apply only sealed operator.
SET LOCAL ROLE postgres;
DO $pre66$BEGIN
 IF lajur.registri_pembelian_aset65()IS DISTINCT FROM'%s'OR to_regprocedure('lajur.registri_ppn_aset66()')IS NOT NULL
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0066%%')OR %s THEN RAISE EXCEPTION 'Exact65 source and absent66 required';END IF;
END $pre66$;
SET LOCAL ROLE lajur_pilot_owner;
"""%(PRIOR,' OR '.join(guards))
 return pre+(ROOT/'qa/ppn_aset66/shared_tax.sql').read_text()+'\n\n'.join(fn()for _,_,fn in names)+'\n'+registry()
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();raw=render().encode();Path(a.output).write_bytes(raw);print(hashlib.sha256(raw).hexdigest(),len(raw))
