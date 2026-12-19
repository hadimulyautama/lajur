"""Exact source binding for the released worker and reviewed Sales UI successor."""
import os,subprocess
BASE="4a68bf6886c7cce4097dd91e615b50ed23d32c46"
WORKER_ARTIFACT="7c6724f9d69ab37637db5e92a1d8c8fa7583ba48"
INTEGRATION_BASE="b06f6c6a57799cb7bdcd039498b128ef8a8cb2bd"
INTEGRATION_TREE="4f7af6a5baf70496c18533ce31d6ed27e5590d94"
RELEASE132="4d4eb83c09394b300e3c045d4b60ba297a71f395"
RELEASE132_TREE="ec4d0d48657a782df7bcf21b58fbc267dc459118"
WORKER_PATHS={".github/workflows/worker-profile100.yml","rebuild/qa/worker100/profile_worker.py","rebuild/app/jadwal_runner.py","rebuild/app/worker_metadata.py","rebuild/tests/test_worker_preflight.py"}
FOLLOWUP_PATHS={".github/workflows/worker-profile100.yml","rebuild/qa/worker100/source_binding164.py","rebuild/tests/test_metadata_catalogue111.py","rebuild/qa/penawaran/browser_pg.py","rebuild/tests/test_persediaan_nav96.py","rebuild/tests/test_report_catalog_host110.py","rebuild/tests/test_static_cache119.py"}
BINDING_REVIEW_BASE="772ff5bc51ff1cee0e662b4b2c78b9ee42bae39b"
BINDING_PATH="rebuild/qa/worker100/source_binding164.py"
SALES_UI_BLOBS={"rebuild/app/navigasi_halaman.py":"9eaa4aeeea30c6c349d72d585105af2f08471383","rebuild/app/penjualan_navigasi.py":"f7bdad94d68f7ac996f22448f6c24ff3e279064b"}
SUCCESSOR_PATHS=set(SALES_UI_BLOBS)|{"rebuild/qa/worker100/source_binding164.py"}
def git(*args):
 return subprocess.check_output(["git",*args],text=True).strip()
def paths(base,head):
 return set(git("diff","--name-only",base,head).splitlines())
def verify_binding_artifact(head):
 # Anchor the first binding-only artifact to the immutable review base.
 # Later edits, including comments, must not silently become the accepted seal.
 subprocess.run(["git","merge-base","--is-ancestor",BINDING_REVIEW_BASE,head],check=True)
 revisions=git("rev-list","--reverse","--topo-order","--ancestry-path",BINDING_REVIEW_BASE+".."+head,"--",BINDING_PATH).splitlines()
 assert revisions
 artifact=revisions[0]
 assert git("rev-parse",artifact+"^")==BINDING_REVIEW_BASE
 assert paths(BINDING_REVIEW_BASE,artifact)=={BINDING_PATH}
 assert git("rev-parse",head+":"+BINDING_PATH)==git("rev-parse",artifact+":"+BINDING_PATH)
def verify():
 head=os.environ["HEAD"]
 assert os.environ["BASE"]==BASE
 assert git("rev-parse","HEAD")==head
 assert git("rev-parse",INTEGRATION_BASE+"^{tree}")==INTEGRATION_TREE
 assert paths(BASE,WORKER_ARTIFACT)==WORKER_PATHS
 subprocess.run(["git","merge-base","--is-ancestor",WORKER_ARTIFACT,INTEGRATION_BASE],check=True)
 subprocess.run(["git","merge-base","--is-ancestor",INTEGRATION_BASE,RELEASE132],check=True)
 assert git("rev-parse",RELEASE132+"^{tree}")==RELEASE132_TREE
 assert paths(INTEGRATION_BASE,RELEASE132)==FOLLOWUP_PATHS
 subprocess.run(["git","merge-base","--is-ancestor",RELEASE132,head],check=True)
 # Preserve both immutable prior proofs, then bind this successor exactly.
 # No ignored files, subset acceptance, retarget or discarded historical failures.
 assert paths(RELEASE132,head)==SUCCESSOR_PATHS
 for path,blob in SALES_UI_BLOBS.items():
  assert git("rev-parse",head+":"+path)==blob
 verify_binding_artifact(head)
 # The existing native worker, catalogue and browser checks still run afterward.
if __name__=="__main__":verify()
