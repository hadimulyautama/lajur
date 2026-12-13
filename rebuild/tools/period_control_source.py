"""Private pure source builder. No DB, network, role or registry operations."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def assembled():
 query=(ROOT/'backend/src/persistence/dao/closing_preview.sql').read_text()
 prefix='WITH p AS ('
 assert query.count(prefix)==1 and query.count('), bounds AS(')==1
 tail=query.split('), bounds AS(',1)[1]
 body="WITH p AS(SELECT p_company company,p_start s,p_end e,p_today today,1::int page,1::int account_page,20::int per_page), bounds AS("+tail
 kernel="CREATE FUNCTION lajur._snapshot_kontrol_periode(p_company uuid,p_start date,p_end date,p_today date)RETURNS jsonb LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $period_kernel$\n"+body+"\n$period_kernel$;\nREVOKE ALL ON FUNCTION lajur._snapshot_kontrol_periode(uuid,date,date,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;\n"
 assert '$1'not in kernel and 'generate_series'in kernel
 return kernel+(ROOT/'backend/migrations/pending_period_control.sql').read_text()
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args()
 if args.out.exists():raise FileExistsError('Do not replace a prepared private artifact')
 args.out.write_text(assembled())
