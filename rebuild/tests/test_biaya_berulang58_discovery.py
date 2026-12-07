"""Pure discovery predicates, not native PG/installation/permission evidence.

Evaluate the actual generated SELECT through stdlib SQLite :memory:, with
VALUES-only virtual public catalogs and mechanical PG array/hash shims. No
CREATE/INSERT/UPDATE, external database, actor, business call or PostgreSQL run.
The tiny shim supplies already independently verified native body hashes; it
is deliberately not a second implementation of the selector/whole-tuple guard.
Root's native PostgreSQL negatives remain required before release.
"""
import hashlib
from pathlib import Path
import re
import sqlite3
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import biaya_berulang58_startup as discovery

# Exact independent native epoch evidence: source9a59...,17epochs,zero finance.
COMMON=('55abc36ed18a6792310bb2fc2e2fe87710df0f55a69843f0c75b9cd8044bde2e',
        'a9832da0199133d17ebfecdd7ab7f72a2d0b5b53a484d8b4b1c162d1f0167f5e')
NATIVE={
 42:('4e605702698b001a2bc0913388e27dc727cc5e197d658c52851eb3d39f585b07','39a93aa62f76cf62e3c5544731dc11685494c3f5abea284c3018e021304dbea6',*COMMON),
 45:('bbdec3cb378e8c2cbd95b45a6a0060043c2a04d4844fa3883e4fcf135928ae28','07f60225e6ff63c6fbc2a5563f3c5e63453514015894f885c8ce10f16bedea42',*COMMON),
 46:('daa8a19582338b649417149a75ea256786be630261c839293c49ff5b53f582e9','74a0d85efb87754d51241fcdd9fcfc4e9ec0c818a57b1e6c76d1a9408ce2f7dd',*COMMON),
 53:('fb29d45fcf5e09f4eb748f1f458598e4c163bc2fd14bc5629673e4d27eb99fe8','36f02b8a98d21a638b01951f0674921ed8c7c74df722aa22d995ebfffb679e7e',*COMMON),
}


def literal(value):
    if value is None:return 'NULL'
    if type(value)is int:return str(value)
    return "'"+str(value).replace("'","''")+"'"


def values_cte(name,columns,rows):
    if not rows:return name+'('+','.join(columns)+')AS(SELECT '+','.join('NULL'for _ in columns)+' WHERE 0)'
    return name+'('+','.join(columns)+')AS(VALUES'+','.join('('+','.join(literal(v)for v in row)+')'for row in rows)+')'


def stage_source(epoch):
    path=next((ROOT/'migrations').glob(f'{epoch:04d}_*.sql'))
    source=path.read_text()
    rels=re.findall(r'CREATE TABLE lajur\.([a-zA-Z0-9_]+)',source)
    functions=[]
    for name,args in re.findall(r'CREATE FUNCTION lajur\.([a-zA-Z0-9_]+)\(([^)]*)\)\s*RETURNS',source):
        types=','.join(part.strip().split()[1]for part in args.split(','))if args else''
        functions.append('lajur.'+name+'('+types+')')
    return rels,functions


class Catalog:
    def __init__(self,epoch,body_epoch=None):
        self.relations={};self.functions={};self.markers=[]
        for stage in(45,46,53):
            if epoch>=stage:
                relations,functions=stage_source(stage)
                self.relations.update({name:'r'for name in relations})
                self.functions.update({sig:'sentinel-not-hashed'for sig in functions})
        if epoch>=56:
            self.functions['lajur.permintaan_penjualan56(text,jsonb)']='later-marker'
            self.functions['lajur.kontrak_penjualan56()']='later-marker'
        basis=body_epoch or(53 if epoch>=53 else 46 if epoch>=46 else 45 if epoch>=45 else 42)
        self.functions.update(zip(discovery.SHARED_SIGNATURES,NATIVE[basis]))

    def execute(self,query):
        # Mechanical syntax shims only. All predicate/priority logic is sourceSQL.
        query=query.replace('SELECT FROM','SELECT 1 FROM').replace('ARRAY[','json_array(').replace(']::text[]',')')
        need_with=query.startswith('WITH ')
        procs=[];lookup={}
        for oid,(signature,bodyhash)in enumerate(self.functions.items(),1):
            lookup[signature]=oid;procs.append((oid,1,signature.split('(')[0].split('.')[1],bodyhash))
        ctes=[values_cte('pg_namespace',('oid','nspname'),[(1,'lajur')]),
              values_cte('pg_class',('oid','relnamespace','relname','relkind'),[(i,1,name,kind)for i,(name,kind)in enumerate(self.relations.items(),1)]),
              values_cte('pg_proc',('oid','pronamespace','proname','prosrc'),procs),
              values_cte('migrasi_modul',('versi',),[(x,)for x in self.markers])]
        # Production SQL qualifies only the private registry marker with lajur.
        query=query.replace('lajur.migrasi_modul','migrasi_modul')
        query='WITH '+','.join(ctes)+(','+query[5:]if need_with else' '+query)
        with sqlite3.connect(':memory:')as conn:
            conn.create_function('to_regprocedure',1,lambda signature:lookup.get(signature))
            conn.create_function('convert_to',2,lambda value,encoding:value)
            conn.create_function('sha256',1,lambda already_verified_hash:bytes.fromhex(already_verified_hash))
            conn.create_function('encode',2,lambda data,encoding:data.hex())
            return conn.execute(query).fetchone()[0]

    def footprint(self):return bool(self.execute(discovery.FOOTPRINT))


class DiscoveryTests(unittest.TestCase):
    def test_exact_native_tuple_evidence_and_sql_pins_remain_unchanged(self):
        self.assertEqual(discovery.PREDECESSOR_HASHES,NATIVE)
        self.assertEqual(hashlib.sha256((ROOT/'migrations/0058_biaya_berulang.sql').read_bytes()).hexdigest(),discovery.MIGRATION_SHA)
        self.assertEqual(discovery.EXPECTED,'6491ca10114c8219d285350aec6d779a93db123bced902cddca8663f38543cd6')

    def test_all_legitimate_predecessor_epochs_are_absent_not_partial58(self):
        for epoch in range(42,58):
            with self.subTest(epoch=epoch):
                catalog=Catalog(epoch)
                expected=53 if epoch>=53 else 46 if epoch>=46 else 45 if epoch>=45 else 42
                self.assertEqual(catalog.execute(discovery.PREDECESSOR_SQL),expected)
                self.assertFalse(catalog.footprint())

    def test_physical_sentinel_contract_matches_all_canonical_source_names_and_signatures(self):
        for epoch in(45,46,53):
            relations,functions=stage_source(epoch)
            self.assertEqual(tuple(relations),discovery.STAGE_RELATIONS[epoch])
            self.assertEqual(tuple(functions),discovery.STAGE_FUNCTIONS[epoch])
        self.assertEqual(len(discovery.EXCLUSIVE_FUNCTIONS),21)
        new_functions=stage_source(58)[1]
        self.assertEqual({s.split('(')[0].split('.')[1]for s in new_functions},set(discovery.EXCLUSIVE_FUNCTIONS))

    def test_42_body_transplant_into_full56_is_partial_not_accepted_history(self):
        catalog=Catalog(56,42)
        self.assertEqual(catalog.execute(discovery.PREDECESSOR_SQL),53)
        self.assertTrue(catalog.footprint())

    def test_mixed_45_46_tuple_fails(self):
        catalog=Catalog(46)
        catalog.functions[discovery.SHARED_SIGNATURES[0]]=NATIVE[45][0]
        self.assertTrue(catalog.footprint())

    def test_unknown_and_missing_shared_body_fail(self):
        for mode in('unknown','missing'):
            with self.subTest(mode=mode):
                catalog=Catalog(56)
                if mode=='unknown':catalog.functions[discovery.SHARED_SIGNATURES[0]]='0'*64
                else:del catalog.functions[discovery.SHARED_SIGNATURES[0]]
                self.assertTrue(catalog.footprint())

    def test_partial_higher_stage_cannot_fall_back_to_lower_tuple(self):
        for epoch in(45,46,53):
            with self.subTest(epoch=epoch):
                catalog=Catalog(epoch)
                del catalog.functions[discovery.STAGE_FUNCTIONS[epoch][0]]
                self.assertIsNone(catalog.execute(discovery.PREDECESSOR_SQL))
                self.assertTrue(catalog.footprint())

    def test_one_higher_private_helper_is_incomplete_not_an_older_epoch(self):
        catalog=Catalog(46)
        catalog.functions['lajur._status_tagihan53(uuid)']='sentinel-not-hashed'
        self.assertIsNone(catalog.execute(discovery.PREDECESSOR_SQL));self.assertTrue(catalog.footprint())

    def test_missing_lower_dependency_or_wrong_relation_kind_fails(self):
        for mode in('missing45','view46'):
            with self.subTest(mode=mode):
                catalog=Catalog(56)
                if mode=='missing45':del catalog.relations['dp_pemesanan45']
                else:catalog.relations['pengiriman46']='v'
                self.assertIsNone(catalog.execute(discovery.PREDECESSOR_SQL));self.assertTrue(catalog.footprint())

    def test_unexpected_shared_or_sentinel_overload_fails_closed(self):
        for signature in('lajur.kunci_request_biaya(text,text)','lajur._status_tagihan53(text)'):
            with self.subTest(signature=signature):
                catalog=Catalog(56);catalog.functions[signature]='sentinel-not-hashed'
                self.assertTrue(catalog.footprint())

    def test_any_new58_exclusive_function_including_private_or_overload_is_partial(self):
        for name in discovery.EXCLUSIVE_FUNCTIONS:
            with self.subTest(name=name):
                catalog=Catalog(42);catalog.functions['lajur.'+name+'(text,text)']='new58-private-or-overload'
                self.assertTrue(catalog.footprint())

    def test_any_new58_relation_alone_is_partial(self):
        for name in discovery.RELATIONS:
            with self.subTest(name=name):
                catalog=Catalog(42);catalog.relations[name]='r'
                self.assertTrue(catalog.footprint())

    def test_startup_orphan_marker_is_detected_without_exposing_registry_to_app(self):
        catalog=Catalog(56);catalog.markers=[discovery.VERSION]
        self.assertFalse(catalog.footprint())
        self.assertTrue(catalog.execute(discovery.STARTUP_FOOTPRINT))
        self.assertNotIn('migrasi_modul',discovery.FOOTPRINT)

if __name__=='__main__':unittest.main()
