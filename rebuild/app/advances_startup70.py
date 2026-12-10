"""Supplier advances70. A partial footprint or an uncalibrated successor fails closed."""
import hashlib,re
from . import purchasing_startup69 as prior
VERSION='0070_uang_muka_pembelian'
PRIOR_MIGRATION_SHA='de71c6008c7a9871942a7b24d936aae60c2bdc2a12b24a891c828e8b2a8f59aa'
MIGRATION_SHA='611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f'
EXPECTED='fc95ef00b6324af0ab2d041dcb1742a803853e78dc9c49be413b475955be0074'
SYSTEM_AFTER='8add294bfb6016afb5ff7ea1e0ea48a3861ece4125e52dc1a17c0613e90e206c'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_BEFORE={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '61fd473c1a5250dbcb73de1e48fdc97100ddeae0b19ec0a3c50f4f2f24abcac0', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '3e8970110912ce772f1f7f0370c0743e5ea1fb51160a15245c91154df4612d96', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '44e2e35ed9e796aab7aae951e9de71a84faedd90c4ee27c4e7d337de0f02c1e9', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '727dee4dccafabd026c69553aa71252e7cb3a1dc3351b7e750e9e6b21f43a41a', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'ce8d052a9222d28abe04c0ad524e7e5b16e10bf3096a8f654a386697212f2d76', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '3309e2f11f88586977d681520c081ad1764375709d9aa2aa41e4d16140fddf23', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '3ae4b6a195441cc93cbeb38275ffa73222dc35002b0d08d5335057df3211f54d', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '48bdcf71c5907cfaabea59bce437ff87e822959e72a3ddba54c1e1878d4a8f3f', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '036de39da275ce5293587a56f2888043ebd0e8b8dfefb1bd20e45923dff44fa0', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': 'f6de5fbb111950f296dca8983128ed288f077790b223de1347daf487e1dc0453'}
PRIOR_AFTER={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': 'efc8ce23c2a129ee883a8c4ba35c9174174a9f2c4c66ef344948079502cc1c5b', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '8add294bfb6016afb5ff7ea1e0ea48a3861ece4125e52dc1a17c0613e90e206c', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': 'ce7f86a320b13256e21a5b05ae6cf281b4736e07836f8b221f1188e600ee2356', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '5fdfa7f235b4e1e5aac8b8d84d1aaa413946d4f4d818c2965d2149cdde6b25ea', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'ccf465fde9eeb4644074fe7cafefb67d4d42c847cd570989c7fa9f487cbb2328', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '5e2ea03d040f8ff92fb32d665d6f77808467c7d82eb15c5270680c1be0440099', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'e7c29a6d9e8dc7f95c0007724579607ed7dc0d63f8c16590ee34639e5e3bb437', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': 'a16bd5289933f1ddee5a186be9efad48b6baa4b36f1203d3aab084a9978c1706', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '8984504a41b2d3d64919f358bc556b487e2270ef03ca841678c8b12b6001d5fc', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': 'ab8a4bdeee574f0f5efde90d08a50552901e7c32a1cd1e91f2ffc0f4a116dd55'}
NEW_TABLES=('nomor_uang_muka70','dokumen_uang_muka70','versi_uang_muka70')
NEW_FUNCTIONS=('_alokasi_tagihan70','_sisa_dp_event70','_sumber_invoice_uang70','_saldo_barang_uang70',
 '_kejadian_pengadaan_inti69_70','_saldo_pengadaan_inti69_70','_snapshot_uang_muka_inti69_70',
 '_sumber_tagihan_inti69_70','_ringkasan_penyelesaian_inti69_70','_snapshot_penyelesaian_inti69_70',
 '_snapshot_uang_barang70','_jaga_kontrol_persediaan_uang70','_perintah_uang70','_snapshot_uang70',
 'pratinjau_uang_muka_pembelian70','simpan_uang_muka_pembelian70','_status_permintaan_uang70','batalkan_permintaan_uang_muka70','jaga_bukti_uang70',
 '_ringkasan_uang70','baca_uang_muka_pembelian70','registri_uang_muka70')
SHARED_TABLES=('peristiwa_pembelian_aset65','profil_persediaan','request_aset_kandidat','pembayaran_pembelian','versi_penyelesaian69')
SHARED_FUNCTIONS=('_simpan_uang_muka_pengadaan65','_kejadian_pengadaan65','_saldo_pengadaan65',
 '_snapshot_uang_muka_pengadaan65','_sumber_tagihan_pembelian65','_ringkasan_penyelesaian69','_snapshot_penyelesaian69',
 'cek_identitas_stok26','cek_kunci_transfer','_mulai_request_keuangan_aset62','registri_penyelesaian69')
TABLES=tuple(dict.fromkeys(prior.TABLES+NEW_TABLES+SHARED_TABLES))
FUNCTIONS=tuple(dict.fromkeys(prior.FUNCTIONS+NEW_FUNCTIONS+SHARED_FUNCTIONS))
CATALOG,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Prior69 table catalogue differs')
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Prior69 function catalogue differs')
REGISTRY='SELECT lajur.registri_uang_muka70()'
AVAILABLE="SELECT to_regprocedure('lajur.registri_uang_muka70()')IS NOT NULL"
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN("+','.join("'"+x+"'"for x in NEW_TABLES)+"))OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN("+','.join("'"+x+"'"for x in NEW_FUNCTIONS)+"))"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0070%')"

def digest(v):return type(v)is str and re.fullmatch('[0-9a-f]{64}',v)is not None

def pinned():
 if not(prior.pinned()and prior.MIGRATION_SHA==PRIOR_MIGRATION_SHA
  and all(digest(v)for v in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER))
  and type(PRIOR_BEFORE)is dict and type(PRIOR_AFTER)is dict
  and bool(PRIOR_AFTER)and set(PRIOR_BEFORE)==set(PRIOR_AFTER)):return False
 checks=list(prior.catalogue_checks())
 observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks}
 return(len(observed)==len(checks)and PRIOR_REGISTRY_SHA not in PRIOR_BEFORE
  and all(digest(k)and k in observed and observed[k]==v and digest(PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items())
  and observed.get(PRIOR_REGISTRY_SHA)==prior.MIGRATION_SHA)

def installed(c):return c.execute(FOOTPRINT).fetchone()==(True,)

def catalogue_checks():
 for q,p,e in prior.catalogue_checks():
  key=hashlib.sha256(q.encode()).hexdigest()
  if key==PRIOR_REGISTRY_SHA:yield REGISTRY,None,MIGRATION_SHA
  else:yield q,p,PRIOR_AFTER.get(key,e)
 yield CATALOG,None,EXPECTED

def ready(c):
 from . import supplier_money_startup71 as successor
 if successor.present(c):return successor.ready(c)
 return pinned()and installed(c)and c.execute(AVAILABLE).fetchone()==(True,)and all(c.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())

async def async_ready(c):
 from . import supplier_money_startup71 as successor
 if await(await c.execute(successor.FOOTPRINT)).fetchone()==(True,):return await successor.async_ready(c)
 if not pinned()or await(await c.execute(FOOTPRINT)).fetchone()!=(True,):return False
 if await(await c.execute(AVAILABLE)).fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  if await(await c.execute(q,p)).fetchone()!=(e,):return False
 return True

def expected_system_catalogue(c):
 from . import supplier_money_startup71 as successor
 if successor.present(c):return successor.expected_system_catalogue(c)
 present=c.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not ready(c):raise ValueError('Metadata DP Pembelian belum terverifikasi.')
 return SYSTEM_AFTER
