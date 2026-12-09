"""Receiving68 source contract. Uncalibrated or partial metadata fails closed."""
import hashlib,re
from . import pengadaan_startup67 as prior
VERSION='0068_penerimaan_barang'
PRIOR_MIGRATION_SHA='7cd342ac6a1b841d76ab4f4663e04669e3c94696ca168d943ce047929455e103'
# Set only from the sealed native calibration/restore protocol, never from live.
MIGRATION_SHA='e82f7354c3682c0827bef13caf17af126471082d6ebc89da75ab1542e7b16c84'
EXPECTED='8c1e12595956dc449b15f15669802289e419f398c34b8a1b566df870ecc7477e'
SYSTEM_AFTER='6d9195f0666996ca78b398ebee18b1e1838036bbfebd76dc5ee9515ba0f36c3d'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_BEFORE={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': '305dd0b77ce8b37391cd5c910b8e50244da3a2221fbd04e2d7840c9e43e1ed3e', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '4f79b8d4296297724f8e78a7ca954005d0a4ed085ef6f0d514c02c5ee0712eb6', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '283e62ef07ae1ddf53a16501c8379a3191ea83c18456f227bf6ac70a10d71d7c', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '1547e356e516b707011e83c51bb8f854a69e015314251a429408d54bc2255307', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '5a599c2938ebace4cbbeb8cc8c2af29e8ac5f2ce3dabb3901cdfe662217edf0c', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '08d78d2105ee00c34aeaa7da02b3881dd55f0ffac0315633a551f3deeb1238d9', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': 'f813286a8ef675d9a0c30896241be3deb5661be79ccddc307af9564c813c6290', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'd090e41b706b25a2c039fed8d8df4a43f7d6115a16e1c9b4c00254dc7dd63b7a', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '74103178bd7e1f7dcf6a8a0d13466b1aff3134ff97510f0bffaea2853293b835'}
PRIOR_AFTER={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': '4efd1e84232976352c6910227979381a611d6cadab0558abc2f07604ab7e6120', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': 'b0b1b62106dfcbcaea71fd9c9d20682430c2b98b62c7924699a159cf5056cdc4', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '6d9195f0666996ca78b398ebee18b1e1838036bbfebd76dc5ee9515ba0f36c3d', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': 'e06c36f598e98859492b035e1c27ce12d65d80b4e4318627d4147f4a218c397a', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'f7c7669227894310e6cbb1bcbb7f525ad32fa3d737ff888ddacd544349ab1061', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '2c75352732c0578a412799fbbe64a2708b537454c459ca1f447ec3b5d0131ac7', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '8f17cb8b9219b63e81b8c5085c3cb43d4e3fba6f7b85cbd3bd88b3d8c85c5d55', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'ced334177d8a7737c0c57b425c04eac4342cebe2297061c8812b0591e6c9a2a7', 'd5c605b3b8dee65474ca237867a7239f279dfbe724469486d81b192a3996d5bf': '3bc1829f33449346a9553b4fa0b4ab29f87ee7b8552e72385e7f71e429a6b156'}
NEW_TABLES=('nomor_penerimaan_barang68', 'penerimaan_barang68', 'versi_penerimaan_barang68', 'item_penerimaan_barang68', 'leg_penerimaan_barang68', 'item_leg_penerimaan68', 'akun_kontrol_pemasok68')
NEW_FUNCTIONS=('_baca_pesanan_penerimaan68', '_basis_penerimaan68', '_catat_leg_penerimaan68', '_generasi_biaya29', '_generasi_biaya_inti67_68', '_id_penerimaan68', '_isian_penerimaan68', '_jumlah_penerimaan68', '_jurnal_penerimaan68', '_kunci_penerimaan68', '_nilai_bertahap68', '_periode_penerimaan68', '_ringkasan_penerimaan68', '_riwayat_penerimaan68', '_snapshot_penerimaan68', '_sumber_nomor_jurnal37', '_sumber_nomor_jurnal_inti67_68', '_tanggal_penerimaan68', '_teks_penerimaan68', 'baca_penerimaan_barang68', 'jaga_leg_penerimaan68', 'jaga_penerimaan68', 'jaga_peran_akun_penerimaan68', 'pratinjau_penerimaan_barang68', 'registri_penerimaan68', 'simpan_penerimaan_barang68')
# Cross-module account-role triggers must be pinned, including contacts/tax.
TABLES=tuple(dict.fromkeys(prior.TABLES+NEW_TABLES+('rekening','kontak','biaya_terutang','item_dokumen_biaya','versi_pajak')))
FUNCTIONS=tuple(dict.fromkeys(prior.FUNCTIONS+NEW_FUNCTIONS))
CATALOG,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Prior67 table catalogue differs')
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Prior67 function catalogue differs')
REGISTRY='SELECT lajur.registri_penerimaan68()'
AVAILABLE="SELECT to_regprocedure('lajur.registri_penerimaan68()')IS NOT NULL"
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
PRESENCE_FUNCTIONS=tuple(x for x in NEW_FUNCTIONS if x not in ('_generasi_biaya29','_sumber_nomor_jurnal37'))
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN("+','.join("'"+x+"'"for x in NEW_TABLES)+"))OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN("+','.join("'"+x+"'"for x in PRESENCE_FUNCTIONS)+"))"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0068%')"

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
 if not pinned():return False
 from . import purchasing_startup69 as successor
 if successor.installed(c):return successor.ready(c)
 return installed(c)and c.execute(AVAILABLE).fetchone()==(True,)and all(c.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())

async def async_ready(c):
 if not pinned():return False
 from . import purchasing_startup69 as successor
 if await(await c.execute(successor.STARTUP_FOOTPRINT)).fetchone()==(True,):return await successor.async_ready(c)
 if await(await c.execute(FOOTPRINT)).fetchone()!=(True,):return False
 if await(await c.execute(AVAILABLE)).fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  if await(await c.execute(q,p)).fetchone()!=(e,):return False
 return True

def expected_system_catalogue(c):
 from . import purchasing_startup69 as successor
 if successor.installed(c):return successor.expected_system_catalogue(c)
 present=c.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not ready(c):raise ValueError('Metadata Penerimaan Barang belum terverifikasi.')
 return SYSTEM_AFTER
