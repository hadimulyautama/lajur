"""Proposed guard binding for official review; not wired into any workflow."""
import os,subprocess
BASE="4a68bf6886c7cce4097dd91e615b50ed23d32c46"
WORKER_ARTIFACT="7c6724f9d69ab37637db5e92a1d8c8fa7583ba48"
INTEGRATION_BASE="b06f6c6a57799cb7bdcd039498b128ef8a8cb2bd"
INTEGRATION_TREE="4f7af6a5baf70496c18533ce31d6ed27e5590d94"
WORKER_PATHS={".github/workflows/worker-profile100.yml","rebuild/qa/worker100/profile_worker.py","rebuild/app/jadwal_runner.py","rebuild/app/worker_metadata.py","rebuild/tests/test_worker_preflight.py"}
FOLLOWUP_PATHS={".github/workflows/worker-profile100.yml","rebuild/qa/worker100/source_binding164.py","rebuild/tests/test_metadata_catalogue111.py","rebuild/qa/penawaran/browser_pg.py","rebuild/tests/test_persediaan_nav96.py","rebuild/tests/test_report_catalog_host110.py","rebuild/tests/test_static_cache119.py"}
def git(*args):
 return subprocess.check_output(["git",*args],text=True).strip()
def paths(base,head):
 return set(git("diff","--name-only",base,head).splitlines())
def verify():
 head=os.environ["HEAD"]
 assert os.environ["BASE"]==BASE
 assert git("rev-parse","HEAD")==head
 assert git("rev-parse",INTEGRATION_BASE+"^{tree}")==INTEGRATION_TREE
 assert paths(BASE,WORKER_ARTIFACT)==WORKER_PATHS
 subprocess.run(["git","merge-base","--is-ancestor",WORKER_ARTIFACT,INTEGRATION_BASE],check=True)
 subprocess.run(["git","merge-base","--is-ancestor",INTEGRATION_BASE,head],check=True)
 # Exact integration delta, never a subset, ignored-path list, reset or retarget.
 assert paths(INTEGRATION_BASE,head)==FOLLOWUP_PATHS
 # This scope proof never marks old failures PASS. The unchanged native worker,
 # metadata and browser checks must execute on this exact head afterward.
if __name__=="__main__":verify()
