"""Close lot72's source catalogue over the new native sales-return adapter.

Final fragment follows the purchase74 pin extension. A separately labelled
fixture-only delta starts from native73, because that lab does not contain the
purchase/asset74 fragments. Neither artifact changes the checker or learns pins
from an application request. Pin values require a separate reviewed rehearsal.
"""
from pathlib import Path
import hashlib,json,argparse,re
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
parser=argparse.ArgumentParser();parser.add_argument('--fixture-name',default='API74-NATIVE-LOT-PIN-CANDIDATE.sql');args=parser.parse_args();assert re.fullmatch(r'API74-[A-Za-z0-9-]+\.sql',args.fixture_name)
base=W/'backend/migrations/0074_purchase_return_bridge.sql'
a,payload,b=base.read_text().split('$payload_return74$');prior,=[r for r in json.loads(payload)if r['signature']=='lajur._pin_sumber_lot72(text)']
anchor="WHEN'sales_return'THEN names:=ARRAY['peristiwa_penjualan47','gerakan_penjualan47','item_retur_penjualan47'];functions:=ARRAY['_catat_retur_fisik47','_catat_balik_retur_fisik47','_vektor_retur_fisik47'];"
names=['peristiwa_penjualan47','gerakan_penjualan47','retur_penjualan47','item_retur_penjualan47','sumber_penyerahan47','versi_pengiriman46']
funcs=['_penyerahan_retur47','_penyerahan_retur_fisik74','_retur_efektif50','_snapshot_koreksi_retur50','_snapshot_koreksi_retur_inti74','_simpan_koreksi_retur_inti74','simpan_koreksi_retur47','simpan_koreksi_retur_sumber74','pratinjau_koreksi_retur_sumber74','_dasar_balik_retur50','_jaga_urutan_retur50','_catat_retur_fisik47','_catat_balik_retur_fisik47','_vektor_retur_fisik47','simpan_retur47','_simpan_retur_inti74','simpan_retur_sumber74','_snapshot_retur50','_snapshot_retur_inti74','_dasar_retur_pengiriman74','_source_ref_retur_pengiriman74','_tulis_detail_retur50','_validasi_detail_retur52','_validasi_peristiwa_penjualan52','jaga_sumber_retur_pengiriman74','_retur_pengiriman_belum_tagih74','_kuota_pengiriman_belum_tagih74','_validasi_kapasitas_peristiwa55','_validasi_kapasitas_pesanan55','_frontier_pesanan54','_snapshot_tagihan48','rincian_sumber_tagihan53','_belum_tagih_pesanan54','permintaan_penjualan56','pratinjau_retur_sumber74']
funcs+=['_referensi_retur74','_isian_retur50','_intent_retur_api74','_status_retur_api74','_simpan_retur_api74','_sumber_retur_api74','_daftar_sumber_retur_api74','_ringkas_retur_api74','_detail_retur_api74','_daftar_retur_api74','_riwayat_retur_api74','_baca_retur_api74','_pratinjau_retur_api74']
def literals(values):return ','.join("'"+s+"'"for s in values)
replacement="WHEN'sales_return'THEN names:=ARRAY["+literals(names)+"];functions:=ARRAY["+literals(funcs)+"];"
def transform(s):assert s.count(anchor)==1;return s.replace(anchor,replacement)
def emit(old,path,scope):
 r={k:v for k,v in prior.items()if k not in ('old','new','old_sha256')};r.update(old=old,new=transform(old),old_sha256=hashlib.sha256(old.encode()).hexdigest())
 tail=b[:b.index('CREATE CONSTRAINT TRIGGER bukti_penyelesaian74')]
 prefix='-- '+scope+' source-catalogue extension; no checksum bypass or grant.\n'+a[a.index('SET LOCAL ROLE'):]
 path.write_text(prefix+'$payload_return74$'+json.dumps([r],ensure_ascii=False)+'$payload_return74$'+tail)
 return hashlib.sha256(path.read_bytes()).hexdigest()
final=W/'backend/migrations/0074_sales_return_lot_pin.sql'
fixture=Q/args.fixture_name
assert not fixture.exists(),'Keep prior fixture evidence; reconcile before regenerating'
print(json.dumps(dict(status='SOURCE_TRANSFORM_ONLY_NOT_SEALED',final_sha256=emit(prior['new'],final,'Inactive full-package'),fixture_delta_sha256=emit(prior['old'],fixture,'FIXTURE-ONLY native73'),relations=names,functions=funcs)))
