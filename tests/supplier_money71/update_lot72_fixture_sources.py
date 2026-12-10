"""Apply only reviewed unpublished72 function deltas in its synthetic DB.
Before and after must match their independently rollback-probed catalogue pins.
This is not a migration runner for any hosted or published schema.
"""
import hashlib,json,re,sys,subprocess
from native_client import ROOT,DOCKER,literal
from lot72_client import Client
sys.path.insert(0,str(ROOT/'rebuild/tools'))
from physical72_source import assembled,PIN_PATH
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
    source,module,_,_=assembled();m=json.loads((F/'LOT72-FIXTURE-CURRENT.json').read_text());c=Client()
    assert m['container']=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5' and m['database'].startswith('lajur_lot72_') and m['module']!=module
    out=F/('LOT72-FIXTURE-SOURCE-DELTA-'+module[1][:12]+'.json')
    if out.exists():
        failed=json.loads(out.read_text());assert failed['status']=='STOP_RECONCILE_SYNTHETIC_SOURCE_DELTA' and 'commit'not in failed and 'Metadata konversi lot berubah'in failed['error']
        out=out.with_name(out.stem+'-acl-preserved.json')
    assert not out.exists(),'Reconcile existing receipt first'
    def pg(q):
        r=subprocess.run(DOCKER+['exec','-i','-u','postgres',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',m['database']],input=q,text=True,capture_output=True,timeout=45)
        if r.returncode:raise RuntimeError(r.stderr[-3500:])
        return r.stdout
    image="SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'products',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.produk x));"
    before=c.sql(image)
    pg('BEGIN;SET LOCAL ROLE lajur_pilot_owner;SELECT lajur._kontrak_lot72();ROLLBACK;')
    delta='\n'.join((ROOT/'backend/migrations'/('0072_physical_lots_'+name+'.sql')).read_text()for name in('sources','mirror','preview','read'))
    delta=re.sub(r'^CREATE FUNCTION ', 'CREATE OR REPLACE FUNCTION ',delta,flags=re.M)
    if m['module'][1]=='9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741':
        # One reviewed, still-unpublished legacy comparison-body delta. The DO
        # checks the old exact body/security attributes and preserves its OID/ACL.
        correction=(ROOT/'backend/migrations/0072_physical_lots_correction.sql').read_text()
        prefix=correction[:correction.index('CREATE FUNCTION lajur._perubahan_fisik_konversi_lot72(')]
        assert 'DO $balance_comparison33$' in prefix
        delta=prefix+'\n'+delta
    pins=json.loads(PIN_PATH.read_text())['pins']
    getter=re.search(r"CREATE FUNCTION lajur\._pin_instalasi_lot72\(\).*?\$\$;",source,re.S).group(0).replace("CREATE FUNCTION ","CREATE OR REPLACE FUNCTION ",1)
    # Preserve official prosrc whitespace too: startup hashes pg_get_functiondef.
    seal="UPDATE lajur.migrasi_modul SET sha256="+literal(module[1])+" WHERE versi='0072_lot_fisik' AND sha256="+literal(m['module'][1])+";"
    s=dict(status='INTENT_UNPUBLISHED_SYNTHETIC_SOURCE_DELTA',database=m['database'],container=m['container'],before_module=m['module'],module=module,before=before,financial_writes=False,beta_changes=False)
    def save():out.write_text(json.dumps(s,indent=2)+'\n')
    save()
    try:
        # The complete official assembler grants the four human façades after
        # private REVOKEs. Reapplying the read fragment must preserve that same
        # existing public-reader ACL; no private/table privilege is added.
        existing=c.sql("SELECT to_jsonb(has_function_privilege('lajur_pilot_a','lajur.baca_konversi_lot72(text,jsonb)','EXECUTE')AND has_function_privilege('lajur_pilot_b','lajur.baca_konversi_lot72(text,jsonb)','EXECUTE'));");assert existing is True
        restore_reader_acl='GRANT EXECUTE ON FUNCTION lajur.baca_konversi_lot72(text,jsonb)TO lajur_pilot_a,lajur_pilot_b;'
        body=delta+'\n'+restore_reader_acl+'\n'+getter+'\n'+seal+'\nSELECT lajur._kontrak_lot72();'
        pg('BEGIN;'+body+'ROLLBACK;');s['dry_run']='PASS_ROLLED_BACK';save()
        pg('BEGIN;'+body+'COMMIT;');s['commit']='ACK_OBSERVED';save()
        after=c.sql(image);assert before==after
        s.update(status='PASS_REVIEWED_SYNTHETIC72_SOURCE_DELTA',after=after);save()
        previous=(F/'LOT72-FIXTURE-CURRENT.json').read_bytes();archive=F/('LOT72-FIXTURE-HISTORY-'+hashlib.sha256(previous).hexdigest()[:16]+'.json');assert not archive.exists();archive.write_bytes(previous)
        m.update(module=module,source_delta=str(out.relative_to(ROOT)));(F/'LOT72-FIXTURE-CURRENT.json').write_text(json.dumps(m,indent=2)+'\n')
        print(json.dumps(dict(status=s['status'],module=module,journals=after['journals'])))
    except Exception as e:
        s.update(status='STOP_RECONCILE_SYNTHETIC_SOURCE_DELTA',error=str(e));save();raise
if __name__=='__main__':main()
