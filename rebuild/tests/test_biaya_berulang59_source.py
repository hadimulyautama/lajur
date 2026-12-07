"""Pure59 source/patch contracts only; no SQL execution or PostgreSQL fixture."""
import hashlib
from pathlib import Path
import re
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
import biaya_berulang59_generator as gen

EXPECTED_PATCHES={
 'lajur.normalisasi_biaya_berulang58(jsonb)',
 'lajur._cek_template_biaya58(uuid,jsonb)',
 'lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid)',
 'lajur.jaga_pelaksanaan_biaya_berulang58()',
 'lajur.status_biaya_berulang58(uuid)',
}
HELPERS={
 '_item_dasar_biaya_berulang59','_normalisasi_biaya_berulang59',
 '_cek_template_biaya_berulang59','_isian_biaya_berulang59',
 '_bukti_isian_biaya_berulang59','_bukti_item_ppn_biaya_berulang59',
 '_baris_ppn_biaya_berulang59','registri_biaya_berulang59',
}


def function(source,name):
    return source.split('CREATE FUNCTION lajur.'+name+'(',1)[1].split('AS $$',1)[1].split('$$;',1)[0]


class Source59(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql=gen.TARGET.read_text();cls.prefix=cls.sql.split(gen.MARKER)[0]
        cls.patches=gen.specifications();cls.by_name={sig: (old,new)for sig,label,old,new,definer,vol in cls.patches}

    def test_frozen58_and_generated_tail_are_exact(self):
        self.assertEqual(hashlib.sha256(gen.BASE.read_bytes()).hexdigest(),gen.BASE_SHA)
        self.assertEqual(gen.render(),self.sql)
        self.assertEqual(len(self.patches),5)
        self.assertEqual(set(self.by_name),EXPECTED_PATCHES)

    def test_all_surgical_bodies_pin_source_and_preserve_oid_acl_attributes(self):
        for spec in self.patches:
            signature,label,old,new,definer,vol=spec
            with self.subTest(signature=signature):
                self.assertNotEqual(old,new)
                block=gen.patch_sql(spec)
                self.assertIn(gen.sha(old),block);self.assertIn(gen.sha(new),block)
                self.assertIn("to_jsonb(p)-'prosrc'",block)
                self.assertIn('after_attrs IS DISTINCT FROM before_attrs',block)
                self.assertIn('length(replace(definition,src',block)
                self.assertIn("p.proowner='lajur_pilot_owner'::regrole",block)
                self.assertIn("p.proconfig=ARRAY['search_path=pg_catalog']",block)
                self.assertIn('p.prosecdef='+str(definer).lower(),block)
                self.assertIn("p.provolatile='"+vol+"'",block)

    def test_legacy_normalizer_body_is_untouched_after_new_explicit_dispatch(self):
        old,new=self.by_name['lajur.normalisasi_biaya_berulang58(jsonb)']
        dispatch=" IF p?'kontrak'THEN RETURN lajur._normalisasi_biaya_berulang59(p);END IF;\n"
        self.assertEqual(new.replace(dispatch,''),old)
        body=function(self.prefix,'_normalisasi_biaya_berulang59')
        self.assertIn("jsonb_typeof(p->'kontrak')IS DISTINCT FROM'number'",body)
        self.assertIn("p->>'kontrak'IS DISTINCT FROM'59'",body)
        self.assertIn("IF NOT vat OR base->>'referensi'=''",body)
        self.assertIn("IF i?'pajak_id'OR i?'kredit_ppn'THEN",body)
        self.assertIn("p-'kontrak'",body)
        self.assertNotIn('FROM lajur.pajak',body)
        self.assertNotIn('clock_timestamp',body)

    def test_no_tax_isian_snapshot_save_jadwalproof_and_origin_functions_not_patched(self):
        for signature in ('lajur._isian_biaya_berulang58(jsonb,date)',
                          'lajur.simpan_biaya_berulang58(uuid,integer,uuid,text,jsonb)',
                          'lajur.jaga_jadwal_biaya_berulang58()',
                          'lajur.jaga_asal_biaya_berulang58()'):
            self.assertNotIn(signature,self.by_name)
        self.assertFalse(any('_snapshot_biaya_berulang58'in sig for sig in self.by_name))
        resolver=function(self.prefix,'_isian_biaya_berulang59')
        self.assertIn('RETURN lajur._isian_biaya_berulang58(p_item,p_tanggal)',resolver)

    def test_occurrence_uses_scheduled_day_and_ordered_master_locks(self):
        body=function(self.prefix,'_isian_biaya_berulang59')
        self.assertIn('ORDER BY x.id FOR SHARE',body)
        self.assertIn('AND x.mulai<=p_tanggal ORDER BY x.mulai DESC LIMIT 1',body)
        query=body.split('SELECT * INTO v FROM lajur.versi_pajak',1)[1].split('LIMIT 1;',1)[0]
        self.assertNotIn('metode',query);self.assertNotIn('perlakuan',query)
        self.assertLess(body.index('ORDER BY x.mulai DESC LIMIT 1'),body.index("v.metode<>'umum'"))
        self.assertNotIn('clock_timestamp',body);self.assertNotIn('CURRENT_DATE',body)

    def test_template_check_does_not_guess_today_rate_or_future_account_union(self):
        body=function(self.prefix,'_cek_template_biaya_berulang59')
        self.assertIn("NOT m.aktif OR m.arah<>'beli'",body)
        self.assertNotIn('FROM lajur.versi_pajak',body)
        self.assertNotIn('FOR SHARE',body)
        self.assertNotIn('clock_timestamp',body)
        self.assertIn('First/next occurrence min-net/gross/MAX/50',body)

    def test_known_worker_receipt_precedes_mutable_resolver_and_ordinary_writers(self):
        old,new=self.by_name['lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid)']
        first_return=new.index('RETURN lajur._hasil_biaya_berulang58')
        self.assertLess(first_return,new.index('PERFORM lajur._awal_biaya_berulang58'))
        self.assertLess(first_return,new.index('rows:=lajur._isian_biaya_berulang59'))
        for text in ('revision:=lajur.simpan_draf_dokumen_biaya(doc,0,save_key,',
                     'journal:=lajur.posting_multibaris_biaya(doc,revision,post_key);'):
            self.assertEqual(old.count(text),1);self.assertEqual(new.count(text),1)
        self.assertNotIn('INSERT INTO lajur.draf',self.prefix)
        self.assertNotIn('INSERT INTO lajur.jurnal',self.prefix)

    def test_tax_failures_are_narrow_and_keep_the_atomic_failed_attempt_contract(self):
        old,new=self.by_name['lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid)']
        self.assertIn("WHEN SQLSTATE 'P0059' THEN state:='gagal';reason:='pajak';journal:=NULL;rows:=NULL;terposting:='[]'",new)
        self.assertIn("ELSIF s.payload->>'kontrak'='59'AND message IN(",new)
        self.assertIn('ELSE RAISE;END IF;',new)
        self.assertEqual(new.count("interval'5 minutes'"),old.count("interval'5 minutes'"))
        self.assertEqual(new.count('EXCEPTION'),old.count('EXCEPTION'))
        self.assertIn("'penerima'::text, 'data'::text, 'identitas'::text, 'pajak'::text",gen.CONSTRAINT)
        self.assertNotIn('UPDATE lajur.pelaksanaan',gen.CONSTRAINT)
        self.assertNotIn('DISABLE TRIGGER',self.sql)

    def test_new_srf_aliases_do_not_collide_with_plpgsql_variables(self):
        bodies={name:function(self.prefix,name)for name in HELPERS if name!='registri_biaya_berulang59'}
        bodies['template_dispatch']=self.by_name['lajur._cek_template_biaya58(uuid,jsonb)'][1]
        found=0
        for name,body in bodies.items():
            declared=body.split('BEGIN',1)[0]
            locals_=set(re.findall(r'(?:DECLARE|;)\s*([a-z_][a-z0-9_]*)\s+(?:jsonb|uuid|integer|numeric|date|text|boolean|lajur[.])',declared,re.I))
            aliases=re.findall(r'jsonb_array_elements\(p_item\)\s+(?:AS\s+)?([a-z_][a-z0-9_]*)',body,re.I)
            with self.subTest(name=name):
                self.assertFalse(locals_.intersection(aliases),'SRF row alias masks a PL/pgSQL variable')
                self.assertNotIn('jsonb_array_elements(p_item)i',body)
                for alias in aliases:
                    if alias.lower()in('where','loop'):continue
                    self.assertEqual(alias,'entry')
                    self.assertIn('AS entry(value)',body)
                    self.assertIn('entry.value->>',body)
                    found+=1
        self.assertEqual(found,4)

    def test_proof_never_calls_mutable_resolver_or_current_master(self):
        for name in ('_bukti_isian_biaya_berulang59','_bukti_item_ppn_biaya_berulang59'):
            body=function(self.prefix,name)
            with self.subTest(name=name):
                self.assertNotIn('FROM lajur.pajak ',body)
                self.assertNotIn('_isian_biaya_berulang59(',body)
                self.assertNotIn('clock_timestamp',body)
                self.assertNotIn('ORDER BY x.mulai DESC',body)
                self.assertIn('FROM lajur.versi_pajak',body)

    def test_proof_preserves_all_old_lineage_role_and_anchor_checks(self):
        old,new=self.by_name['lajur.jaga_pelaksanaan_biaya_berulang58()']
        for text in ('lajur._konteks_biaya_berulang58(\'sistem\')',
                     'NEW.snapshot IS DISTINCT FROM expected',
                     'lajur._snapshot_biaya_berulang58(',
                     'AND x.payload=jsonb_build_array(0,',
                     'NEW.ordinal-1',
                     'm.jangkar_dokumen_id,m.jangkar_urutan',
                     "MESSAGE='Pelaksanaan gagal meninggalkan hasil Biaya sebagian'",
                     "MESSAGE='Jurnal canonical tidak sesuai rincian Biaya Berulang'"):
            self.assertEqual(new.count(text),old.count(text));self.assertGreater(old.count(text),0)
        self.assertIn("IF s.payload->>'kontrak'='59'THEN",new)
        self.assertIn('_bukti_isian_biaya_berulang59',new)
        self.assertIn('_bukti_item_ppn_biaya_berulang59',new)

    def test_only_metadata_is_granted_no_new_public_business_api(self):
        names=set(re.findall(r'CREATE FUNCTION lajur\.([a-zA-Z0-9_]+)',self.prefix))
        self.assertEqual(names,HELPERS)
        grants=re.findall(r'GRANT EXECUTE ON FUNCTION (.*?)\n TO (.*?);',self.prefix,re.S)
        self.assertEqual(grants,[('lajur.registri_biaya_berulang59()','lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor')])
        for forbidden in ('GRANT SELECT','CREATE TABLE','SET ROLE','SET SESSION AUTHORIZATION','COMMIT;'):
            self.assertNotIn(forbidden,self.sql)
        self.assertIn('FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',self.prefix)

if __name__=='__main__':unittest.main()
