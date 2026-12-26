"""Exact worker proofs and sealed presentation-only successors through UI213."""
import os,subprocess
BASE="4a68bf6886c7cce4097dd91e615b50ed23d32c46"
WORKER_ARTIFACT="7c6724f9d69ab37637db5e92a1d8c8fa7583ba48"
INTEGRATION_BASE="b06f6c6a57799cb7bdcd039498b128ef8a8cb2bd"
INTEGRATION_TREE="4f7af6a5baf70496c18533ce31d6ed27e5590d94"
RELEASE132="4d4eb83c09394b300e3c045d4b60ba297a71f395"
RELEASE132_TREE="ec4d0d48657a782df7bcf21b58fbc267dc459118"
WORKER_PATHS={".github/workflows/worker-profile100.yml","rebuild/qa/worker100/profile_worker.py","rebuild/app/jadwal_runner.py","rebuild/app/worker_metadata.py","rebuild/tests/test_worker_preflight.py"}
FOLLOWUP_PATHS={".github/workflows/worker-profile100.yml","rebuild/qa/worker100/source_binding164.py","rebuild/tests/test_metadata_catalogue111.py","rebuild/qa/penawaran/browser_pg.py","rebuild/tests/test_persediaan_nav96.py","rebuild/tests/test_report_catalog_host110.py","rebuild/tests/test_static_cache119.py"}
SALES_BINDING_REVIEW_BASE="772ff5bc51ff1cee0e662b4b2c78b9ee42bae39b"
RELEASE138="32326f74ebd4c9d5ab1584eb07eabc28875967c8"
RELEASE138_TREE="b7104ccbe9ad199204f2e8207dedb1cc9a27dd24"
UI_REVIEW_BASE="59ea646957a5ea150c2681e4883e89c6ca4ba5c3"
UI_BLOBS={"frontend/src/closing-preview/App.tsx":"965351cf1c52ff509b8f740a0a73be6fa58ee67c","frontend/src/dashboard/App.tsx":"9175ff19fb592c8be6ff07913f4cbd9503a5ecf7","frontend/src/period-control/App.tsx":"f5fdea70f7a757492dea667b4fd4990220375353","frontend/src/lot-conversion/App.tsx":"71eb44947c248bc381d9517f52ee3a31c6f0831e","frontend/src/sales-returns/main.tsx":"22cd8f740dd53bfdb91d8674c785af23ad327d87","frontend/src/components/PageTitle.tsx":"a78bb3d45ebbf7136a0802010ce35a9e4387a3ab","frontend/src/components/page-title.scss":"51b2d4f2068cc60340b525f6b6d215b958d37024","rebuild/app/pembelian_navigasi67.py":"e4299c691886cdf75ebf7d8875e06071679f9d07","rebuild/app/konversi_tampilan.py":"d21720d026b5619e4d3ab0443dd78ececfcbbb1e","rebuild/app/biaya_nav.py":"00d1912a7ae9ff8878055b26d274bac09601a1e7","frontend/src/components/PagedTransactions.tsx":"9be69821116caf194e61327fbcfece4f2226c69b","frontend/src/receiving/App.tsx":"ed5d7968f8abdc4d1d0c91d98e98d81f82877b0c","rebuild/qa/penjualan_ux/page_titles213.py":"2a8e46bb4bfc80f8614c2c609298ebd4f9141a5a","rebuild/qa/penjualan_ux/compiled_delta.py":"1942fad434fb67dfa0f496224102eec50e587eb7","frontend/src/components/paged-transactions.scss":"fb2a48a4c1d6a898975b76e2a5809f75486b1181","rebuild/tests/test_purchase_report_nav133.py":"1b302abff07406cbe513d2f724fa658a9a399b8f"}
BINDING_PATH="rebuild/qa/worker100/source_binding164.py"
SALES_UI_BLOBS={"rebuild/app/navigasi_halaman.py":"9eaa4aeeea30c6c349d72d585105af2f08471383","rebuild/app/penjualan_navigasi.py":"f7bdad94d68f7ac996f22448f6c24ff3e279064b"}
SUCCESSOR_PATHS=set(SALES_UI_BLOBS)|{"rebuild/qa/worker100/source_binding164.py"}
def git(*args):
 return subprocess.check_output(["git",*args],text=True).strip()
def paths(base,head):
 return set(git("diff","--name-only",base,head).splitlines())
def verify_binding_artifact(head,review_base):
 # Anchor the first binding-only artifact to the immutable review base.
 # Later edits, including comments, must not silently become the accepted seal.
 subprocess.run(["git","merge-base","--is-ancestor",review_base,head],check=True)
 revisions=git("rev-list","--reverse","--topo-order","--ancestry-path",review_base+".."+head,"--",BINDING_PATH).splitlines()
 assert revisions
 artifact=revisions[0]
 assert git("rev-parse",artifact+"^")==review_base
 assert paths(review_base,artifact)=={BINDING_PATH}
 assert git("rev-parse",head+":"+BINDING_PATH)==git("rev-parse",artifact+":"+BINDING_PATH)
RELEASE140="cadd16f42f113be3881f2ac7022847c59b96c3c6"
RELEASE140_TREE="449b6c1954587b4a0cbc380ce4f3d803c1b8f959"
PURCHASING222_BLOBS={'frontend/src/purchasing-entry/Mount222.test.tsx': '64bf770f779d36984926bc849934d6b619367bfe', 'frontend/src/purchasing-entry/PurchaseEntry.tsx': 'ac0f0196266b27e1fe21623c9fe553518c9ae067', 'frontend/src/purchasing-entry/main.tsx': 'ecd032908ad92ad721452537ed888d52b0c6a31c', 'frontend/src/purchasing-entry/model.ts': '295e08293342cb2ea86e387797ae1d80da71923b', 'frontend/src/purchasing-entry/purchase-entry.css': '726d8ee3ed747795adbcd896229f572b09d20f62', 'frontend/vite.config.ts': 'b49b3abfa68e0a25e7a9ff052cc8f3ace80be3f1', 'rebuild/app/frontend_assets.py': '16f05f935e5c845cd1f4faaeb869184cd0974da1', 'rebuild/app/pengadaan67_web.py': '7e0f71f1b720f6a7f8db98bbf4850f89b80e5e95', 'rebuild/app/purchase_entry221.py': 'b5f374e91015ac9a1af2d0cd8e957d02f4f6994f', 'rebuild/app/sidebar.py': 'd53153c9b2706026627c43668696a977a611977d', 'rebuild/app/web.py': 'f65001093b6bf68476882fa10c910679456bb87d', 'rebuild/qa/penjualan_ux/compiled_delta.py': '1afec940e9e3b23f5391896bb9f95fd4baaa6de0', 'rebuild/qa/penjualan_ux/purchasing_entry222.py': '27479bf510c42e52c529f6c3ca577325f50fa321'}
def verify_ui213(head):
 assert paths(RELEASE138,head)==set(UI_BLOBS)|{BINDING_PATH}
 for path,blob in UI_BLOBS.items():
  assert git("rev-parse",head+":"+path)==blob
 verify_binding_artifact(head,UI_REVIEW_BASE)
def verify_purchasing222(head):
 assert git("rev-parse",RELEASE140+"^{tree}")==RELEASE140_TREE
 verify_ui213(RELEASE140)
 assert paths(RELEASE140,head)==set(PURCHASING222_BLOBS)|{BINDING_PATH}
 for path,blob in PURCHASING222_BLOBS.items():
  assert git("rev-parse",head+":"+path)==blob
 verify_binding_artifact(head,RELEASE140)
PURCHASING222_REVIEWED="2d8e1fbd73af33d8418431498e675ef13ffdb766"
PURCHASING222_FIXTURE_BLOBS={'rebuild/tests/test_pengadaan67_web.py': '3bfd124375168e34c56ffdaa7f32cf93272e2b25', 'rebuild/app/purchase_entry221.py': 'b154b0b065d009557d191dd2a7619af4b3de4717'}
def verify_purchasing222_fixture(head):
 # Preserve the original exact product proof, then accept only the reviewed
 # filtered-request fixture and missing-company response fixes with an immutable seal.
 verify_purchasing222(PURCHASING222_REVIEWED)
 assert paths(PURCHASING222_REVIEWED,head)==set(PURCHASING222_FIXTURE_BLOBS)|{BINDING_PATH}
 for path,blob in PURCHASING222_FIXTURE_BLOBS.items():
  assert git("rev-parse",head+":"+path)==blob
 verify_binding_artifact(head,PURCHASING222_REVIEWED)
PURCHASING222_MERGED="fab1a7307708f4a3c5cebb55701f145289a8a252"
PURCHASING222_CACHE_BLOBS={"rebuild/tests/test_static_cache119.py":"6d383b2f6581984a183f8d1b51254caf5fd3f615"}
def verify_purchasing222_cache(head):
 # Keep the already verified product/fix seals, then accept only the complete
 # manifest-fixture entry list with its separately anchored exact seal.
 verify_purchasing222_fixture(PURCHASING222_MERGED)
 assert paths(PURCHASING222_MERGED,head)==set(PURCHASING222_CACHE_BLOBS)|{BINDING_PATH}
 for path,blob in PURCHASING222_CACHE_BLOBS.items():
  assert git("rev-parse",head+":"+path)==blob
 verify_binding_artifact(head,PURCHASING222_MERGED)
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
 subprocess.run(["git","merge-base","--is-ancestor",RELEASE132,RELEASE138],check=True)
 assert git("rev-parse",RELEASE138+"^{tree}")==RELEASE138_TREE
 assert paths(RELEASE132,RELEASE138)==SUCCESSOR_PATHS
 for path,blob in SALES_UI_BLOBS.items():
  assert git("rev-parse",RELEASE138+":"+path)==blob
 verify_binding_artifact(RELEASE138,SALES_BINDING_REVIEW_BASE)
 subprocess.run(["git","merge-base","--is-ancestor",RELEASE138,head],check=True)
 if head!=RELEASE140 and subprocess.run(["git","merge-base","--is-ancestor",RELEASE140,head],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
  if head!=PURCHASING222_REVIEWED and subprocess.run(["git","merge-base","--is-ancestor",PURCHASING222_REVIEWED,head],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
   if head!=PURCHASING222_MERGED and subprocess.run(["git","merge-base","--is-ancestor",PURCHASING222_MERGED,head],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
    verify_purchasing222_cache(head)
   else:
    verify_purchasing222_fixture(head)
  else:
   verify_purchasing222(head)
 else:
  verify_ui213(head)
 # The existing native worker, catalogue and browser checks still run afterward.
if __name__=="__main__":verify()
