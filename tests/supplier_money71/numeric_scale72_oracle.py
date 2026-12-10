"""Owner-only pure comparator oracle; no financial call, always ROLLBACK."""
import json,subprocess
from pathlib import Path
from native_client import DOCKER,ROOT
F=ROOT/'docs/qa/paket-pemasok-lot71';m=json.loads((F/'LOT72-FIXTURE-CURRENT.json').read_text());assert m['module'][1]=='5a6ad0adafa0355823a802d53e5cf75ccb94affc5e1c3fed6cfd5d9caf48e0e1'
out=F/'LOT72-NUMERIC-SCALE-ORACLE-5a6ad0adafa0.json';assert not out.exists()
q="""BEGIN READ ONLY;SET LOCAL ROLE lajur_pilot_owner;
SELECT jsonb_build_object(
 'quantity_scale_equal',lajur._saldo_dampak_konversi_lot72('{"jumlah":"1","nilai":"600000"}')=lajur._saldo_dampak_konversi_lot72('{"jumlah":"1.00","nilai":"600000.00"}'),
 'zero_scale_equal',lajur._saldo_dampak_konversi_lot72('{"jumlah":"0","nilai":"0"}')=lajur._saldo_dampak_konversi_lot72('{"jumlah":"0.000000","nilai":"0.00"}'),
 'quantity_change_distinct',lajur._saldo_dampak_konversi_lot72('{"jumlah":"1","nilai":"600000"}')IS DISTINCT FROM lajur._saldo_dampak_konversi_lot72('{"jumlah":"1.01","nilai":"600000"}'),
 'money_change_distinct',lajur._saldo_dampak_konversi_lot72('{"jumlah":"1","nilai":"600000"}')IS DISTINCT FROM lajur._saldo_dampak_konversi_lot72('{"jumlah":"1.00","nilai":"600001"}'),
 'numeric_accounts_preserved',lajur._saldo_dampak_konversi_lot72('{"jumlah":"1.00","nilai":"600000","akun":"001"}')->>'akun'='001',
 'other_metadata_preserved',lajur._saldo_dampak_konversi_lot72('{"jumlah":"1.00","nilai":"600000","sumber":{"id":"001"},"metode":"FIFO"}')->'sumber'='{"id":"001"}'::jsonb,
 'unknown_not_zero',lajur._saldo_dampak_konversi_lot72('{"jumlah":"1","nilai":null}')IS DISTINCT FROM lajur._saldo_dampak_konversi_lot72('{"jumlah":"1","nilai":"0"}'),
 'string_type_not_number',lajur._saldo_dampak_konversi_lot72('{"jumlah":"1","nilai":"0"}')IS DISTINCT FROM lajur._saldo_dampak_konversi_lot72('{"jumlah":1,"nilai":"0"}'),
 'unchanged_old_metadata_exclusions',lajur._saldo_dampak_konversi_lot72('{"jumlah":"1","nilai":"0","kejadian":10,"ordinal":30,"terakhir":"2026-12-10"}')='{"jumlah":"1","nilai":"0"}'::jsonb,
 'all_paths_equal',lajur._dampak_konversi33('{"bahan":[{"saldo":{"jumlah":"1","nilai":"20"}}],"hasil_samping":[{"saldo":{"jumlah":"1","nilai":"0"}}],"semua_hasil":[{"saldo":{"jumlah":"1","nilai":"0"}}],"hasil":{"saldo":{"jumlah":"1","nilai":"20"}}}')=lajur._dampak_konversi33('{"bahan":[{"saldo":{"jumlah":"1.00","nilai":"20.00"}}],"hasil_samping":[{"saldo":{"jumlah":"1.0","nilai":"0.00"}}],"semua_hasil":[{"saldo":{"jumlah":"1.0000","nilai":"0"}}],"hasil":{"saldo":{"jumlah":"1.00","nilai":"20"}}}'),
 'reference_distinct',lajur._dampak_konversi33('{"referensi":"001"}')IS DISTINCT FROM lajur._dampak_konversi33('{"referensi":"1"}'),
 'non_balance_quantity_preserved',lajur._dampak_konversi33('{"bahan":[{"jumlah":"1.00","saldo":{"jumlah":"1.00","nilai":"0"}}]}')->'bahan'->0->>'jumlah'='1.00',
 'provenance_distinct',lajur._dampak_konversi33('{"bahan":[{"sumber":"001","saldo":{"jumlah":"1","nilai":"0"}}]}')IS DISTINCT FROM lajur._dampak_konversi33('{"bahan":[{"sumber":"1","saldo":{"jumlah":"1.0","nilai":"0"}}]}'),
 'private_helper_denied',NOT has_function_privilege('lajur_pilot_a','lajur._saldo_dampak_konversi_lot72(jsonb)','EXECUTE')AND NOT has_function_privilege('lajur_pilot_b','lajur._saldo_dampak_konversi_lot72(jsonb)','EXECUTE'));
ROLLBACK;"""
r=subprocess.run(DOCKER+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d',m['database']],input=q,text=True,capture_output=True,timeout=20)
if r.returncode:raise RuntimeError(r.stderr[-1800:])
proof=json.loads(r.stdout);assert len(proof)==14 and all(v is True for v in proof.values()),proof
out.write_text(json.dumps(dict(status='PASS_PURE_COMPARATOR_ORACLE',module=m['module'],proof=proof,financial_writes=False,transaction='READ ONLY + ROLLBACK',limits=['Private pure comparison unit only; not browser or release proof']),indent=2)+'\n');print('PASS14 comparator assertions; no financial calls or COMMIT')
