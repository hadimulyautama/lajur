"""Readback only after install ACK; no repeated seed/install."""
import json
from native_client import ROOT
from lot72_sources_client import DB,MODULE,MANIFEST,Client
from setup_lot72_sources import pg
def main():
    path=ROOT/'docs/qa/paket-pemasok-lot71/LOT72-SOURCES-PREPARE-6c41cdbdb4f3.json'
    s=json.loads(path.read_text());assert s['status']=='STOP_RECONCILE_SOURCE_PREPARE'and s['install']=='COMMIT_ACK_OBSERVED'
    c=Client();public=c.sql("SELECT jsonb_build_object('module',lajur.registri_lot_fisik72(),'journals',(SELECT count(*)FROM lajur.jurnal));")
    private=json.loads(pg(DB,"BEGIN READ ONLY;SELECT jsonb_build_object('policy',(SELECT count(*)FROM lajur.kebijakan_lot72),'queue',(SELECT count(*)FROM lajur.antrean_lot72),'events',(SELECT count(*)FROM lajur.peristiwa_lot72));ROLLBACK;"))
    assert public['module']==MODULE and public['journals']==s['before_install']['journals'] and private==dict(policy=0,queue=0,events=0)
    s.update(status='PASS_SEPARATE_SOURCE_PREPARE',current=None,installed=public|private,verification_note='Application SELECT on private policy denied as designed; readback by authorized READ ONLY observer only')
    path.write_text(json.dumps(s,indent=2)+'\n')
    m=json.loads(MANIFEST.read_text());m.update(status='PASS_SEPARATE_SOURCE_FIXTURE',source_prepare=str(path.relative_to(ROOT)),verification=s['installed']);MANIFEST.write_text(json.dumps(m,indent=2)+'\n')
    print(json.dumps(dict(status=s['status'],installed=s['installed'],database=DB)))
if __name__=='__main__':main()
