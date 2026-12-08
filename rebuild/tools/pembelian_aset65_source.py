"""Deterministic successor65 renderer. No database action on import."""
from pathlib import Path
import hashlib,re
import pembelian_pembayaran65_source as pembayaran65
from aset64_source import definition,once,body
ROOT=Path(__file__).resolve().parents[1]
VERSION='0065_pembelian_aset_berunit'
PINS={63:'ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6',62:'0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0',64:'64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'}
def source(n):
 p=list((ROOT/'migrations').glob(f'{n:04d}_*.sql'));assert len(p)==1
 raw=p[0].read_bytes();assert hashlib.sha256(raw).hexdigest()==PINS[n];return raw.decode()
def replacement_functions():
 a,b=source(62),source(64);result={}
 fn=definition(a,'simpan_aset_register')
 fn=once(fn,"p_data->>'mode' NOT IN('dengan','tanpa')","p_data->>'mode' NOT IN('dengan','tanpa','belum_ditentukan')")
 needle="  IF p_aksi='ubah_info'AND old.mode IS DISTINCT FROM p_data->>'mode'AND to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN"
 fn=once(fn,needle,"""  IF p_aksi='ubah_info'AND old.mode IS DISTINCT FROM p_data->>'mode'
  AND EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilihan penyusutan menjadi dasar rencana; tidak diubah atau dijeda melalui informasi aset';END IF;
"""+needle);result['simpan_aset_register(uuid,integer,uuid,text,jsonb)']=fn
 fn=definition(a,'saldo_nonstok_kandidat')
 fn=fn[:fn.index('AS $$')]+"AS $$SELECT lajur._saldo_pengadaan65('aset_legacy',(SELECT perusahaan_id FROM lajur.konteks()),p_id)$$;"
 result['saldo_nonstok_kandidat(uuid)']=fn
 fn=definition(a,'saldo_perolehan_aset62')
 fn=once(fn,' RETURN lajur.saldo_nonstok_kandidat($1);',""" IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=((SELECT perusahaan_id FROM lajur.konteks()),$1))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit aset memakai tagihan induk Pembelian; saldo utang tidak dihitung per unit';END IF;
 RETURN lajur.saldo_nonstok_kandidat($1);""")
 result['saldo_perolehan_aset62(uuid)']=fn
 fn=definition(a,'simpan_nonstok_kandidat')
 needle=' SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();'
 dispatch="""
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id,id)=(t,p_id,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._simpan_uang_muka_pengadaan65('aset_legacy',p_id,p_event,p_key,p_aksi,p_data,p_asal,p_fp);
 END IF;"""
 fn=once(fn,needle,needle+dispatch);result['simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)']=fn
 fn=definition(source(63),'_selesai_request_keuangan_aset62')
 needle="  SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;"
 fn=once(fn,needle,"""  SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))
  OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload)
   AND jenis IN('dp','alokasi','balik'))INTO valid;""");result['_selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)']=fn
 fn=definition(b,'snapshot_nonstok_kandidat')
 needle=' IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;'
 fn=once(fn,needle,needle+"""
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id,id)=(t,p_id,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._snapshot_uang_muka_pengadaan65('aset_legacy',p_id,p_event,p_aksi,p_data,p_asal);
 END IF;
 IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u WHERE(u.perusahaan_id,u.perolehan_id)=(t,p_id))
 AND NOT EXISTS(SELECT FROM lajur.konteks_pembelian_anak65 c JOIN lajur.identitas_unit_pembelian65 u
 ON(u.perusahaan_id,u.dokumen_id,u.perolehan_id)=(c.perusahaan_id,c.dokumen_id,c.perolehan_id)
 WHERE(c.perusahaan_id,c.backend,c.transaksi,c.perolehan_id,c.aksi)=(t,pg_backend_pid(),pg_current_xact_id_if_assigned()::text::bigint,p_id,p_aksi))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit berasal dari Pembelian bersama; keuangan dan pembalik dicatat melalui dokumen induk, bukan per unit';END IF;
""")
 start=fn.index(" IF p_aksi='dp' THEN debit:=profile.akun_dp;cash:=p_data->>'akun_kas';credit:=cash;")
 stop=fn.index(" ELSIF p_aksi='akui' THEN",start)
 fn=fn[:start]+" IF p_aksi='akui' THEN"+fn[stop+len(" ELSIF p_aksi='akui' THEN"):]
 start=fn.index("  IF p_aksi='alokasi'THEN")
 stop=fn.index("  ELSE cash:=p_data->>'akun_kas';credit:=cash;END IF;",start)
 fn=fn[:start]+"  cash:=p_data->>'akun_kas';credit:=cash;"+fn[stop+len("  ELSE cash:=p_data->>'akun_kas';credit:=cash;END IF;"):]
 result['snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)']=fn
 fn=definition(a,'buat_perolehan_aset62')
 fn=once(fn,' PERFORM lajur._kontrak_aset62();',""" PERFORM lajur._kontrak_aset62();
 IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,aset_id)=((SELECT perusahaan_id FROM lajur.konteks()),$3))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aset sudah berasal dari Pembelian bersama; buka dokumen induk';END IF;
""");result['buat_perolehan_aset62(uuid,uuid,uuid,uuid,text,date,text,text)']=fn
 fn=definition(a,'_sumber_nomor_jurnal37')
 fn=once(fn,'DECLARE old_source record;new_count integer;','DECLARE old_source record;new_count integer;group_event lajur.peristiwa_pembelian_aset65%ROWTYPE;original lajur.peristiwa_pembelian_aset65%ROWTYPE;')
 needle=' SELECT * INTO STRICT old_source FROM lajur._sumber_jurnal61_aset62(p_perusahaan,p_jurnal);'
 fn=once(fn,needle,needle+"""
 SELECT * INTO group_event FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal);
 IF FOUND THEN
  IF old_source.mesin<>'LAMA'OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal))
  OR EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal))THEN
   RAISE EXCEPTION 'Satu jurnal memiliki beberapa sumber Pembelian';END IF;
  SELECT * INTO original FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id)=(p_perusahaan,group_event.asal_id);
  RETURN QUERY SELECT CASE coalesce(original.jenis,group_event.jenis)WHEN'dp'THEN'DPA'WHEN'alokasi'THEN'AAP'WHEN'bayar'THEN'BAT'END,
   group_event.id,CASE WHEN group_event.jenis='balik'THEN'balik'ELSE'catat'END,original.jurnal_id;
  RETURN;
 END IF;
""");result['_sumber_nomor_jurnal37(uuid,uuid)']=fn
 return result

def registry():
 rows=[]
 for n in range(4,65):
  ps=list((ROOT/'migrations').glob(f'{n:04d}_*.sql'));assert len(ps)==1
  rows.append("('%s','%s')"%(ps[0].stem,hashlib.sha256(ps[0].read_bytes()).hexdigest()))
 return """CREATE FUNCTION lajur.registri_pembelian_aset65()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0065_pembelian_aset_berunit'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=62
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES %s),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0065_pembelian_aset_berunit')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_pembelian_aset65()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_pembelian_aset65()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_dependensi_aset64()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT '64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'::text WHERE lajur.registri_pembelian_aset65()IS NOT NULL
$$;
"""%(','.join(rows))

def render():
 # Exact predecessor bodies/ACL are checked before any table/index change.
 a,b=source(62),source(64);old={
 'simpan_aset_register(uuid,integer,uuid,text,jsonb)':definition(a,'simpan_aset_register'),
 'snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)':definition(b,'snapshot_nonstok_kandidat'),
 'buat_perolehan_aset62(uuid,uuid,uuid,uuid,text,date,text,text)':definition(a,'buat_perolehan_aset62'),
 '_sumber_nomor_jurnal37(uuid,uuid)':definition(a,'_sumber_nomor_jurnal37'),
 'registri_dependensi_aset64()':definition(b,'registri_dependensi_aset64')}
 old.update({sig:definition(pembayaran65.source(),sig.split('(')[0])for sig in pembayaran65.replacements()})
 old.update({sig:definition(source(63 if sig.startswith('_selesai_request')else 62),sig.split('(')[0])for sig in ['saldo_nonstok_kandidat(uuid)','saldo_perolehan_aset62(uuid)','simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)','_selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)']})
 guards=["(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.%s'))IS DISTINCT FROM'%s'"%(sig,hashlib.sha256(body(fn).encode()).hexdigest())for sig,fn in old.items()]
 pre="""-- One reviewed successor: commercial documents, receipt plans and atomic unit recognition.
SET LOCAL ROLE postgres;
DO $before65$BEGIN
 IF lajur.registri_dependensi_aset64()IS DISTINCT FROM'64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0065%%')OR to_regclass('lajur.dokumen_pembelian65')IS NOT NULL
 OR %s THEN RAISE EXCEPTION 'Exact64 and absent65 required; reconcile without retry';END IF;
END $before65$;
SET LOCAL ROLE lajur_pilot_owner;
"""%('\n OR '.join(guards))
 docs=(ROOT/'qa/pembelian_barang_baru/source65.sql').read_text();group=(ROOT/'qa/pembelian_barang_baru/group65.sql').read_text()
 needle=" IF EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65 WHERE(perusahaan_id,penawaran_id)=(t,p_id))THEN"
 docs=once(docs,needle,""" IF p_rev>0 AND(
 EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_id))
 OR EXISTS(SELECT FROM lajur.penerimaan_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_id)AND x.status='diterima'AND x.revisi=(SELECT max(revisi)FROM lajur.penerimaan_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,p_id)))
 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_id)AND x.jenis<>'balik'AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 z WHERE(z.perusahaan_id,z.asal_id)=(t,x.id))))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian memiliki penerimaan, aset atau keuangan aktif; selesaikan koreksi sumber lebih dahulu';END IF;
"""+needle)
 # PostgreSQL resolves referenced tables at first call; both source sections are installed atomically.
 constraint="""ALTER TABLE lajur.aset_register DROP CONSTRAINT aset_register_mode_check;
ALTER TABLE lajur.aset_register ADD CONSTRAINT aset_register_mode_check CHECK(mode IN('dengan','tanpa','belum_ditentukan'));
"""
 cleanup="""CREATE FUNCTION lajur.jaga_konteks_pembelian65()RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF EXISTS(SELECT FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi)=(NEW.perusahaan_id,NEW.backend,NEW.transaksi))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konteks pengakuan unit belum ditutup; transaksi dibatalkan';END IF;RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_konteks_pembelian65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER konteks_selesai65 AFTER INSERT ON lajur.konteks_pembelian_anak65 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_konteks_pembelian65();
"""
 group_tables,group_functions=group.split('CREATE FUNCTION lajur._kunci_invoice_aset65',1)
 return pre+docs+'\n'+group_tables+'\n'+pembayaran65.render()+'\n'+(ROOT/'qa/pembelian_barang_baru/uang_muka65.sql').read_text()+'\nCREATE FUNCTION lajur._kunci_invoice_aset65'+group_functions+'\n'+(ROOT/'qa/pembelian_barang_baru/utang65.sql').read_text()+'\n'+constraint+'\n\n'.join(replacement_functions().values())+'\n'+registry()+cleanup
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);v=p.parse_args()
 raw=render().encode();Path(v.output).write_bytes(raw);print(hashlib.sha256(raw).hexdigest(),len(raw))
