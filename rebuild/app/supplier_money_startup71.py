"""Exact71 financial integrity gate. This does not authorize package release.
Native calibration proves exact70 predecessor and71 metadata; HTTP/browser,
all financial families, restore and the physical-lot feature remain release gates.
"""
import hashlib,re
from . import advances_startup70 as prior
VERSION='0071_uang_pemasok'
PRIOR_MIGRATION_SHA='611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f'
MIGRATION_SHA='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
EXPECTED='98eb393459f2f376e91c9badb03aa735a677a5d2eb7756b8d4b8e19053f6eaed'
SYSTEM_AFTER='7d0af33deaf889f58ea6c716065a532ff05c31a1ec7c1a376f712b3c9f2ac3ca'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_BEFORE={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': 'ada55538219de7925683f8dce374e2c275210d385b6e7508f08fd9c2b5d202f1', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': 'efc8ce23c2a129ee883a8c4ba35c9174174a9f2c4c66ef344948079502cc1c5b', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '8add294bfb6016afb5ff7ea1e0ea48a3861ece4125e52dc1a17c0613e90e206c', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': 'ce7f86a320b13256e21a5b05ae6cf281b4736e07836f8b221f1188e600ee2356', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '5fdfa7f235b4e1e5aac8b8d84d1aaa413946d4f4d818c2965d2149cdde6b25ea', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'ccf465fde9eeb4644074fe7cafefb67d4d42c847cd570989c7fa9f487cbb2328', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '5e2ea03d040f8ff92fb32d665d6f77808467c7d82eb15c5270680c1be0440099', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'e7c29a6d9e8dc7f95c0007724579607ed7dc0d63f8c16590ee34639e5e3bb437', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': 'a16bd5289933f1ddee5a186be9efad48b6baa4b36f1203d3aab084a9978c1706', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '8984504a41b2d3d64919f358bc556b487e2270ef03ca841678c8b12b6001d5fc', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': 'ab8a4bdeee574f0f5efde90d08a50552901e7c32a1cd1e91f2ffc0f4a116dd55', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': 'fc95ef00b6324af0ab2d041dcb1742a803853e78dc9c49be413b475955be0074'}
PRIOR_AFTER={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': 'a9a41579ff1eddf0279199331b768b62423c25b9dbce42fee136c7828fb66002', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '1c0810bad7883dd7cbc6e5f0dbd6cabb99285ba1507511d3663ca354c8fe657a', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '7d0af33deaf889f58ea6c716065a532ff05c31a1ec7c1a376f712b3c9f2ac3ca', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '115f39ff162cfab56a69ebb915618015d72d6843657eb242d0710ab8d5457ae5', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'd023df80d42fa2168cac3a182ba096f0c4b54bf0e493affcea31607d862e4c93', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'df4abb0a942d44028e8c48c0342db02cc5884497995c2e1fa053afc5520dc3a8', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '1eeafc27c3138a3207fdc0063f01c7d407f7d675fe8427cabe72999dd46fe3f0', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'a033444c24e70886c1bed0adbf5b5cd9f90c9d28a66e95afbe763bdbf55a1ac2', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '8690b8232c44a99a75f8f7580d71de064a9924d91f29221b030a0e1afe016a85', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': 'ba6ce9d7e3ec5cd7ac5402621dea8a190f8010d9a24d4853d4c6dbf4ccf028fc', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '8edcfdc49a75c963167aec292affd1c00e920a446e525548b7b0d3e040fd2c9f', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '8379f4238bb23bc2061c7ff8dd2d7e71eac3dfc2e2b002b9a5477f626ab69b0d'}
NEW_TABLES=('nomor_uang_pemasok71', 'dokumen_uang_pemasok71', 'versi_uang_pemasok71', 'leg_uang_pemasok71', 'alokasi_bayar_pemasok71')
NEW_FUNCTIONS=('_apply_supplier_money71', '_calon_dp_supplier71', '_calon_invoice_supplier71', '_cancel_supplier_money71', '_jaga_leg_supplier_money71', '_jaga_perubahan_tagihan_supplier71', '_jaga_supplier_money71', '_pembayaran_pembelian71', '_perintah_supplier_money71', '_plan_supplier_money71', '_refund_dp71', '_ringkasan_supplier_money71', '_saldo_pembayaran_inti70_71', '_saldo_pengadaan_inti70_71', '_sisa_dp_event_inti70_71', '_snapshot_supplier_money71', '_snapshot_uang_muka_inti70_71', '_status_supplier_money71', '_sumber_invoice_supplier71', '_sumber_invoice_uang_inti70_71', '_sumber_nomor_jurnal_inti70_71', '_sumber_refund71', 'baca_uang_pemasok71', 'batalkan_permintaan_uang_pemasok71', 'pratinjau_uang_pemasok71', 'registri_uang_pemasok71', 'simpan_uang_pemasok71')
TABLES=tuple(dict.fromkeys(prior.TABLES+NEW_TABLES))
FUNCTIONS=tuple(dict.fromkeys(prior.FUNCTIONS+NEW_FUNCTIONS))
CATALOG,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Exact70 table catalogue required')
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Exact70 function catalogue required')
REGISTRY='SELECT lajur.registri_uang_pemasok71()'
AVAILABLE="SELECT to_regprocedure('lajur.registri_uang_pemasok71()')IS NOT NULL"
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN("+','.join("'"+x+"'"for x in NEW_TABLES)+"))OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN("+','.join("'"+x+"'"for x in NEW_FUNCTIONS)+"))"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0071%')"
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
def digest(v):return type(v)is str and re.fullmatch('[0-9a-f]{64}',v)is not None

def pinned():
 if not(prior.pinned()and prior.MIGRATION_SHA==PRIOR_MIGRATION_SHA and all(digest(v)for v in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER))and set(PRIOR_BEFORE)==set(PRIOR_AFTER)and bool(PRIOR_BEFORE)):return False
 checks=list(prior.catalogue_checks());observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks}
 return len(observed)==len(checks)and PRIOR_REGISTRY_SHA not in PRIOR_BEFORE and observed.get(PRIOR_REGISTRY_SHA)==PRIOR_MIGRATION_SHA and all(digest(k)and observed.get(k)==v and digest(PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items())

def present(c):
 row=c.execute(FOOTPRINT).fetchone()
 if row not in((True,),(False,)):raise ValueError('Metadata pembayaran/refund pemasok tidak tersedia.')
 return row==(True,)

def catalogue_checks():
 for q,p,e in prior.catalogue_checks():
  key=hashlib.sha256(q.encode()).hexdigest()
  if key==PRIOR_REGISTRY_SHA:yield REGISTRY,None,MIGRATION_SHA
  else:yield q,p,PRIOR_AFTER.get(key,e)
 yield CATALOG,None,EXPECTED

def ready(c):
 from . import lot_startup72 as lot
 if lot.present(c):return lot.ready(c)
 return pinned()and present(c)and c.execute(AVAILABLE).fetchone()==(True,)and all(c.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())

def installed(c):
 if not present(c):return False
 if not ready(c):raise ValueError('Pembacaan pembayaran/refund pemasok belum terverifikasi lengkap.')
 return True

async def async_ready(c):
 from . import lot_startup72 as lot
 if lot._presence(await(await c.execute(lot.FOOTPRINT)).fetchone()):return await lot.async_ready(c)
 if not pinned()or await(await c.execute(FOOTPRINT)).fetchone()!=(True,):return False
 if await(await c.execute(AVAILABLE)).fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  if await(await c.execute(q,p)).fetchone()!=(e,):return False
 return True

def expected_system_catalogue(c):
 from . import lot_startup72 as lot
 if lot.present(c):return lot.expected_system_catalogue(c)
 row=c.execute(STARTUP_FOOTPRINT).fetchone()
 if row==(False,):return None
 if row!=(True,)or not ready(c):raise ValueError('Metadata pembayaran/refund pemasok belum terverifikasi lengkap.')
 return SYSTEM_AFTER
