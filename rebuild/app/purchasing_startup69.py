"""Successor69 contract. Partial/unsealed metadata is never release-ready."""
import hashlib,re
from . import receiving_startup68 as prior
VERSION='0069_penyelesaian_pembelian'
PRIOR_MIGRATION_SHA='e82f7354c3682c0827bef13caf17af126471082d6ebc89da75ab1542e7b16c84'
# Calibrate from the COMPLETE native install + restore, never an env override.
MIGRATION_SHA='de71c6008c7a9871942a7b24d936aae60c2bdc2a12b24a891c828e8b2a8f59aa'
EXPECTED='f6de5fbb111950f296dca8983128ed288f077790b223de1347daf487e1dc0453'
SYSTEM_AFTER='3e8970110912ce772f1f7f0370c0743e5ea1fb51160a15245c91154df4612d96'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_BEFORE={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': '4efd1e84232976352c6910227979381a611d6cadab0558abc2f07604ab7e6120', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': 'b0b1b62106dfcbcaea71fd9c9d20682430c2b98b62c7924699a159cf5056cdc4', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '6d9195f0666996ca78b398ebee18b1e1838036bbfebd76dc5ee9515ba0f36c3d', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': 'e06c36f598e98859492b035e1c27ce12d65d80b4e4318627d4147f4a218c397a', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'f7c7669227894310e6cbb1bcbb7f525ad32fa3d737ff888ddacd544349ab1061', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '2c75352732c0578a412799fbbe64a2708b537454c459ca1f447ec3b5d0131ac7', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '8f17cb8b9219b63e81b8c5085c3cb43d4e3fba6f7b85cbd3bd88b3d8c85c5d55', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'ced334177d8a7737c0c57b425c04eac4342cebe2297061c8812b0591e6c9a2a7', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '3bc1829f33449346a9553b4fa0b4ab29f87ee7b8552e72385e7f71e429a6b156', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '8c1e12595956dc449b15f15669802289e419f398c34b8a1b566df870ecc7477e'}
PRIOR_AFTER={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': 'ada55538219de7925683f8dce374e2c275210d385b6e7508f08fd9c2b5d202f1', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '61fd473c1a5250dbcb73de1e48fdc97100ddeae0b19ec0a3c50f4f2f24abcac0', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '3e8970110912ce772f1f7f0370c0743e5ea1fb51160a15245c91154df4612d96', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '44e2e35ed9e796aab7aae951e9de71a84faedd90c4ee27c4e7d337de0f02c1e9', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '727dee4dccafabd026c69553aa71252e7cb3a1dc3351b7e750e9e6b21f43a41a', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'ce8d052a9222d28abe04c0ad524e7e5b16e10bf3096a8f654a386697212f2d76', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '3309e2f11f88586977d681520c081ad1764375709d9aa2aa41e4d16140fddf23', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': '3ae4b6a195441cc93cbeb38275ffa73222dc35002b0d08d5335057df3211f54d', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '48bdcf71c5907cfaabea59bce437ff87e822959e72a3ddba54c1e1878d4a8f3f', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '036de39da275ce5293587a56f2888043ebd0e8b8dfefb1bd20e45923dff44fa0'}
NEW_TABLES=('nomor_penyelesaian69','dokumen_penyelesaian69','versi_penyelesaian69','item_penyelesaian69','leg_penyelesaian69')
NEW_FUNCTIONS=('_alokasi_sumber69','_perintah_penyelesaian69','_sumber_penyelesaian69','_valuasi_retur69','_snapshot_penyelesaian69',
 'pratinjau_penyelesaian_pembelian69','_jurnal_penyelesaian69','_kunci_penyelesaian69','simpan_penyelesaian_pembelian69',
 '_sumber_tagihan_inti68_69','_kunci_sumber_tagihan_inti68_69','_sumber_nomor_jurnal_inti68_69','_generasi_biaya_inti68_69',
 'jaga_hubungan_pembelian69','jaga_akun_pembelian69','jaga_bukti_penyelesaian69','jaga_nomor_vendor69',
 '_baca_sumber_penyelesaian69','_ringkasan_penyelesaian69','_riwayat_penyelesaian69','baca_penyelesaian_pembelian69','registri_penyelesaian69')
SHARED_TABLES=('pembelian_barang_stok','tagihan_pembelian65','request_aset_kandidat',
 'dokumen_biaya_stok','dokumen_fisik_stok','peristiwa_stok')
SHARED_FUNCTIONS=('cek_identitas_stok26','cek_kunci_transfer','_mulai_request_keuangan_aset62','jaga_dokumen_biaya29',
 '_sumber_tagihan_pembelian65','_kunci_sumber_tagihan_pembelian65','_sumber_nomor_jurnal37','_generasi_biaya29','registri_penerimaan68')
TABLES=tuple(dict.fromkeys(prior.TABLES+NEW_TABLES+SHARED_TABLES))
FUNCTIONS=tuple(dict.fromkeys(prior.FUNCTIONS+NEW_FUNCTIONS+SHARED_FUNCTIONS))
CATALOG,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Prior68 table catalogue differs')
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Prior68 function catalogue differs')
REGISTRY='SELECT lajur.registri_penyelesaian69()'
AVAILABLE="SELECT to_regprocedure('lajur.registri_penyelesaian69()')IS NOT NULL"
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN("+','.join("'"+x+"'"for x in NEW_TABLES)+"))OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN("+','.join("'"+x+"'"for x in NEW_FUNCTIONS)+"))"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0069%')"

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
 from . import advances_startup70 as successor
 if successor.installed(c):return successor.ready(c)
 return pinned()and installed(c)and c.execute(AVAILABLE).fetchone()==(True,)and all(c.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())

async def async_ready(c):
 from . import advances_startup70 as successor
 if await(await c.execute(successor.FOOTPRINT)).fetchone()==(True,):return await successor.async_ready(c)
 if not pinned()or await(await c.execute(FOOTPRINT)).fetchone()!=(True,):return False
 if await(await c.execute(AVAILABLE)).fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  if await(await c.execute(q,p)).fetchone()!=(e,):return False
 return True

def expected_system_catalogue(c):
 from . import advances_startup70 as successor
 if successor.installed(c):return successor.expected_system_catalogue(c)
 present=c.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not ready(c):raise ValueError('Metadata Penyelesaian Pembelian belum terverifikasi.')
 return SYSTEM_AFTER
