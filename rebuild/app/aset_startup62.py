"""Formal62 successor; stays fail-closed until native metadata review is pinned.

It keeps frozen61 checks, replacing only reviewed metadata deltas and the old
registry slot with a complete predecessor-aware62 RPC. No tenant data is queried.
"""
import hashlib,re
from . import rekonsiliasi_bank_startup61 as prior
VERSION='0062_aset_tetap'
MIGRATION_SHA='0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'
EXPECTED='3745e1e8ef7cc3c1df7c4f861c300b2b7a2cca4bf6347832053688d4edbb8792'
SYSTEM_AFTER='6b085f586e0e021bacb6462f6a71c55c5f3976c35f717b2da96d35911bc2f3c9'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_BEFORE={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': '707ee8043eddadb8134e86c90af2797cb0e05a05795de6aae58b802ad417a71f', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': 'ed34908712a6ccb28ae70070e4cecb6fa4ba1e3e7da6b1aa0a50d4c4561d92bc', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '99c3108b6bbc576f8a4edb0011cb2b598b4c7100ab572bf70f7d13c07ca12766', 'e3d37efb84e3acabd79672b20badce8a5f414bbf40bf068fcec38bd0e9ff57c1': 'f653d52d3ebd2e456f51d9e7e133bf776645b6ada2783f4289337f6ed8b31161', '31262a94bd11a283457b8be3db5101a8bdb19d6bf65460fb8b3b73cfe018cb88': '20cb0a1565efd008510a0ef8b4ebd0a82ce380cf100170532d68e2b7eee04239', 'f730bf7d1072d07aa35c7d3f340fb8d10870a68f82a87d6290b18c14c2b31514': '50d864c4e4bade387f41478a32c86d6fb530cd042a755cb915de09172163b3c0', '98ae717bdf586fab3d65faa6dfa45a920654980543f85498660bddc7e02da190': '7386c47ff58a6c0c4fabf8ac2bb0a2fb1531fdd0ee635b049ac2647487802784'}
PRIOR_AFTER={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': 'f86898836d33551f7773b4bc296d8b604bfece256b689da8380994f103e6fa3a', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '9a33107733a73232098ac6095176d6ce6f06d386a048c6d480f7d50fbc5a1ded', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '6b085f586e0e021bacb6462f6a71c55c5f3976c35f717b2da96d35911bc2f3c9', 'e3d37efb84e3acabd79672b20badce8a5f414bbf40bf068fcec38bd0e9ff57c1': '025045eaa29365533758bf8e1d487fadd5f0f8db41957696574e95e310180317', '31262a94bd11a283457b8be3db5101a8bdb19d6bf65460fb8b3b73cfe018cb88': '15d23733af19c3aaa7197e29e2be53c166f45a50171714bde5e1799b618d827c', 'f730bf7d1072d07aa35c7d3f340fb8d10870a68f82a87d6290b18c14c2b31514': '899a21c8803e1622de13f71b629e4421a19f897a29cbcbbb7a442c8a9d3195ec', '98ae717bdf586fab3d65faa6dfa45a920654980543f85498660bddc7e02da190': '014587b9fb9062f281422290e43e1920dae48f4289dc9f1a79bbd4b2b521bd58'}
TABLES=('asal_pesanan_aset_kandidat', 'aset_register', 'audit_aset_register', 'audit_penawaran_aset_kandidat', 'audit_penerimaan_aset_kandidat', 'audit_rencana_susut_kandidat', 'bukti_penerimaan_aset_kandidat', 'entry_susut_kandidat', 'event_nonstok_kandidat', 'koreksi_susut_kandidat', 'penawaran_aset_kandidat', 'perolehan_nonstok_kandidat', 'profil_akun_aset62', 'profil_nonstok_kandidat', 'profil_susut_posting_kandidat', 'rencana_susut_aset_kandidat', 'request_aset_kandidat', 'review_susut_posting_kandidat', 'urut_aset62')
FUNCTIONS=('_akun_aset_nonkas62', '_jaga_kontrol_persediaan_aset62', '_kas_bank_mulai7', '_konteks_nonstok_kandidat', '_kontrak_aset62', '_kunci_request_aset62', '_mulai_request_keuangan_aset62', '_nomor_aset62', '_selesai_request_keuangan_aset62', '_sumber_jurnal61_aset62', '_sumber_nomor_jurnal37', 'balik_susut62', 'balik_susut_fixture', 'binding_susut_posting_kandidat', 'buat_perolehan_aset62', 'buat_perolehan_nonstok_kandidat', 'bukti_aktif_aset62', 'bukti_aktif_aset_kandidat', 'klaim_request_aset_kandidat', 'kunci_request_biaya', 'posting_susut62', 'posting_susut_fixture', 'registri_aset_tetap62', 'review_susut62', 'review_susut_fixture', 'saldo_nonstok_kandidat', 'saldo_perolehan_aset62', 'simpan_aset_register', 'simpan_aset_register62', 'simpan_nonstok_kandidat', 'simpan_penawaran_aset62', 'simpan_penawaran_aset_kandidat', 'simpan_penerimaan_aset62', 'simpan_penerimaan_aset_kandidat', 'simpan_perolehan_aset62', 'simpan_profil_akun_aset62', 'simpan_rencana_susut62', 'simpan_rencana_susut_kandidat', 'snapshot_koreksi_susut62', 'snapshot_koreksi_susut_kandidat', 'snapshot_nonstok_kandidat', 'snapshot_perolehan_aset62', 'snapshot_posting_susut62', 'snapshot_review_susut62', 'snapshot_review_susut_kandidat', 'snapshot_susut_posting_kandidat')
CATALOG,n=re.subn(r"c.relname IN\([^)]*\)","c.relname IN("+','.join("'"+x+"'"for x in TABLES)+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Frozen61 relation catalogue differs')
CATALOG,n=re.subn(r"p.proname IN\([^)]*\)","p.proname IN("+','.join("'"+x+"'"for x in FUNCTIONS)+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Frozen61 function catalogue differs')
REGISTRY='SELECT lajur.registri_aset_tetap62()'
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
GUARD="""SELECT coalesce(count(*)=1 AND bool_and(
 t.tgfoid=to_regprocedure('lajur._jaga_kontrol_persediaan_aset62()')AND t.tgname='jaga_kontrol_aset62'
 AND t.tgtype=23 AND t.tgenabled='O'AND NOT t.tgisinternal AND NOT t.tgdeferrable AND NOT t.tginitdeferred
 AND t.tgattr::text=(SELECT attnum::text FROM pg_attribute WHERE attrelid=to_regclass('lajur.profil_persediaan')AND attname='akun_persediaan'AND NOT attisdropped)
 AND t.tgargs=''::bytea AND t.tgqual IS NULL AND t.tgconstraint=0 AND t.tgconstrrelid=0 AND t.tgconstrindid=0
 AND t.tgparentid=0 AND t.tgoldtable IS NULL AND t.tgnewtable IS NULL),false)
 FROM pg_trigger t WHERE t.tgrelid=to_regclass('lajur.profil_persediaan')
 AND(t.tgname='jaga_kontrol_aset62'OR t.tgfoid=to_regprocedure('lajur._jaga_kontrol_persediaan_aset62()'))"""
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN("+','.join("'"+x+"'"for x in TABLES)+"))OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN('registri_aset_tetap62','simpan_aset_register62','simpan_profil_akun_aset62'))"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0062_aset_tetap')"

def pinned():
 if not prior.pinned()or not all(prior._digest(v)for v in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER)):return False
 checks=list(prior.catalogue_checks());observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks}
 return(len(checks)==52 and set(PRIOR_BEFORE)==set(PRIOR_AFTER)and bool(PRIOR_AFTER)
  and all(observed.get(k)==v and prior._digest(k)and prior._digest(v)and prior._digest(PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items())
  and observed.get(PRIOR_REGISTRY_SHA)==prior.MIGRATION_SHA)

def installed(c):return c.execute(FOOTPRINT).fetchone()==(True,)

def catalogue_checks():
 for q,p,e in prior.catalogue_checks():
  sha=hashlib.sha256(q.encode()).hexdigest()
  if sha==PRIOR_REGISTRY_SHA:yield REGISTRY,None,MIGRATION_SHA
  else:yield q,p,PRIOR_AFTER.get(sha,e)
 yield CATALOG,None,EXPECTED
 yield GUARD,None,True

def ready(c):return pinned()and installed(c)and all(c.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())

async def async_ready(c):
 if not pinned():return False
 row=await c.execute(FOOTPRINT)
 if await row.fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  row=await c.execute(q,p)
  if await row.fetchone()!=(e,):return False
 return True

def expected_system_catalogue(c):
 present=c.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not ready(c):raise ValueError('Metadata Aset Tetap belum terverifikasi.')
 return SYSTEM_AFTER
