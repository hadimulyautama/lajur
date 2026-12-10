"""DDL-only rollback against the already approved, network-none synthetic70.
No financial calls, GRANT, seed, restore, Beta or CI dispatch in this runner.
"""
from pathlib import Path
import subprocess,hashlib,json,re,sys
ROOT=Path(__file__).resolve().parents[2]
CONTAINER='186805c9d82a'
SOURCE='611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f'
DOCKER=['/usr/local/bin/docker','--context','desktop-linux']
BASE=DOCKER+['exec','-i','-u','postgres',CONTAINER,'psql','-X','-v','ON_ERROR_STOP=1','-d','postgres','-At']
PROBE="SELECT lajur.registri_uang_muka70(),(SELECT count(*)FROM lajur.jurnal),(SELECT count(*)FROM pg_tables WHERE schemaname='lajur');"
def run(sql):return subprocess.run(BASE,input=sql,text=True,capture_output=True,timeout=45)
def main():
    mode=subprocess.run(DOCKER+['inspect','--format','{{.HostConfig.NetworkMode}}',CONTAINER],capture_output=True,text=True,check=True).stdout.strip()
    assert mode=='none','Only the previously approved network-none fixture is eligible'
    before=run(PROBE);assert before.returncode==0 and before.stdout.startswith(SOURCE+'|'),before.stderr
    files=['backend/migrations/0071_supplier_money.sql','backend/migrations/0071_supplier_money_readers.sql','backend/migrations/0071_supplier_money_guards.sql','backend/migrations/0071_supplier_money_numbers.sql','backend/migrations/0071_supplier_money_baca.sql']
    parts=[];pins={}
    for f in files:
        raw=(ROOT/f).read_bytes();s=raw.decode();assert not re.search(r'^\s*(COMMIT|ROLLBACK|BEGIN)\s*;',s,re.M),f
        parts.append(s);pins[f]=hashlib.sha256(raw).hexdigest()
    check="""
DO $private_proof71$ BEGIN
 IF has_function_privilege('lajur_pilot_a','lajur._apply_supplier_money71(uuid,uuid,jsonb)','EXECUTE')
 OR has_function_privilege('lajur_pilot_b','lajur._snapshot_supplier_money71(uuid,uuid,jsonb)','EXECUTE')
 OR has_function_privilege('lajur_pilot_a','lajur._pembayaran_pembelian71()','EXECUTE')
 OR has_table_privilege('lajur_pilot_a','lajur.leg_uang_pemasok71','SELECT')
 OR has_function_privilege('lajur_pilot_a','lajur.simpan_uang_pemasok71(jsonb)','EXECUTE')THEN
 RAISE EXCEPTION 'Private71 helper/table unexpectedly exposed';END IF;
END $private_proof71$;
SELECT 'DDL_COMPILE_PRIVATE_ONLY',count(*)FROM pg_tables WHERE schemaname='lajur';
"""
    r=run('BEGIN;\n'+'\n'.join(parts)+'\n'+check+'\nROLLBACK;\n')
    after=run(PROBE)
    ok=r.returncode==0 and before.stdout==after.stdout and after.returncode==0
    result={'status':'PASS_DDL_PRIVATE_ROLLBACK_ONLY'if ok else'FAIL_DDL_OR_ROLLBACK','source_before':before.stdout.strip(),'source_after':after.stdout.strip(),'container':CONTAINER,'network':mode,'sql_sha256':pins,'exit_code':r.returncode,'stdout_tail':r.stdout[-1800:],'stderr_tail':r.stderr[-4000:],'financial_posting_tested':False}
    (ROOT/'docs/qa/paket-pemasok-lot71/SQL-DDL-ROLLBACK-DELTA.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result));return 0 if ok else 1
if __name__=='__main__':sys.exit(main())
