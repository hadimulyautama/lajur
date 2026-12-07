"""Source-only security/composition contracts; no PostgreSQL, Docker, or CI."""
import ast
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re
from types import ModuleType
import sys
import unittest
from unittest.mock import patch

BASE=Path(__file__).resolve().parents[1]
SQL=(BASE/'migrations/0058_biaya_berulang.sql').read_text()
FUNCS=dict(re.findall(r'CREATE FUNCTION lajur\.(\w+)\([^;]*?\bAS \$\$(.*?)\$\$;',SQL,re.S))
EXPECTED={
 '_kunci_nonce_biaya58','_awal_biaya_berulang58','_parent_biaya_berulang58',
 '_konteks_biaya_berulang58','tanggal_biaya_berulang58','identitas_biaya_berulang58','normalisasi_biaya_berulang58',
 '_isian_biaya_berulang58','_item_terposting_biaya58','_cek_template_biaya58','_hasil_biaya_berulang58','_snapshot_biaya_berulang58',
 'simpan_biaya_berulang58','jalankan_biaya_berulang58','biaya_berulang_jatuh_tempo58','status_biaya_berulang58',
 'catat_kesehatan_biaya_berulang58','registri_biaya_berulang58','jaga_jadwal_biaya_berulang58','jaga_pelaksanaan_biaya_berulang58','jaga_asal_biaya_berulang58'
}

def existing_calendar():
    """Use the real existing pure Python calendar class, without web/DB imports."""
    mod=ModuleType('expense_calendar58_contract')
    mod.__dict__.update(dataclass=dataclass,date=date,monthrange=monthrange)
    path=BASE/'app/jurnal_berulang.py'
    tree=ast.parse(path.read_text())
    nodes=[x for x in tree.body if isinstance(x,ast.ClassDef)and x.name in('Invalid','Schedule')]
    with patch.dict(sys.modules,{mod.__name__:mod}):
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),mod.__dict__)
    return mod.Schedule

class RecurringExpenseSource(unittest.TestCase):
    def test_all_functions_have_a_closed_new_module_identity(self):
        self.assertEqual(set(FUNCS),EXPECTED)
        self.assertEqual(SQL.count('CREATE TABLE lajur.'),5)
        self.assertNotIn('CREATE OR REPLACE',SQL)
        self.assertNotRegex(SQL,r'\bALTER\s+(ROLE|USER|FUNCTION)\b')
        self.assertNotIn('SET SESSION AUTHORIZATION',SQL)

    def test_acl_only_exposes_new_entries_no_direct_core_system_access(self):
        grants=re.findall(r'GRANT EXECUTE ON FUNCTION (.*?);',SQL,re.S)
        self.assertEqual(len(grants),4)
        for grant in grants:
            names=re.findall(r'lajur\.(\w+)\(',grant)
            self.assertTrue(names)
            self.assertTrue(set(names)<=EXPECTED)
            self.assertNotIn('TO PUBLIC',grant)
        system=next(x for x in grants if 'TO lajur_automation_executor' in x)
        self.assertEqual(set(re.findall(r'lajur\.(\w+)\(',system)),
                         {'jalankan_biaya_berulang58','biaya_berulang_jatuh_tempo58'})
        self.assertIn('FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',SQL)

    def test_actor_and_oid_are_derived_from_current_context(self):
        ctx=FUNCS['_konteks_biaya_berulang58']
        self.assertIn('lajur.asal_aktor41()IS DISTINCT FROM p_asal',ctx)
        self.assertIn('FROM lajur.konteks()k JOIN pg_roles r',ctx)
        self.assertIn('r.rolname=session_user AND r.oid=lajur.oid_aktor41()',ctx)
        self.assertIn("lajur._konteks_biaya_berulang58('manusia')",FUNCS['simpan_biaya_berulang58'])
        self.assertIn("lajur._konteks_biaya_berulang58('sistem')",FUNCS['jalankan_biaya_berulang58'])
        self.assertNotIn("s.pengguna_id=a",FUNCS['jalankan_biaya_berulang58'])

    def test_system_composes_existing_writers_after_complete_request_prelock(self):
        body=FUNCS['jalankan_biaya_berulang58']
        request=body.index('lajur._kunci_nonce_biaya58(t,ARRAY[p_key,save_key,post_key])')
        save=body.index('revision:=lajur.simpan_draf_dokumen_biaya(')
        post=body.index('journal:=lajur.posting_multibaris_biaya(')
        event=body.index('INSERT INTO lajur.pelaksanaan_biaya_berulang58')
        self.assertLess(request,save)
        self.assertLess(save,post)
        self.assertLess(post,event)
        self.assertNotRegex(body,r'INSERT INTO lajur\.(jurnal|baris_jurnal|draf|item_dokumen_biaya)\(')
        self.assertIn('EXCEPTION\n   WHEN unique_violation',body)
        self.assertIn('ELSE RAISE;END IF',body)

    def test_deterministic_identity_does_not_include_mutable_version(self):
        body=FUNCS['identitas_biaya_berulang58']
        self.assertIn("'lajur/biaya-berulang58/'",body)
        self.assertIn('p_akar::text',body)
        self.assertIn('p_ordinal::text',body)
        self.assertNotIn('versi',body)
        runner=FUNCS['jalankan_biaya_berulang58']
        for label in('dokumen','save','post'):
            self.assertIn("t,p_akar,p_ordinal,'"+label+"'",runner)
        self.assertIn('Never adopt',runner)

    def test_finite_calendar_delegates_without_changing_existing_36(self):
        body=FUNCS['tanggal_biaya_berulang58']
        self.assertIn('p_bulan NOT BETWEEN 1 AND 120',body)
        self.assertIn('bulan_ke:=1+(p_ordinal::bigint-1)*p_bulan',body)
        self.assertIn('lajur.tanggal_jurnal_berulang36(p_mulai,1,p_selesai,bulan_ke::integer)',body)
        Schedule=existing_calendar()
        for start in(date(2024,1,31),date(2024,2,29),date(2026,12,31),date(9999,12,31)):
            for interval in(1,2,12,13,24,120):
                for ordinal in(1,2,3,1000,100000):
                    with self.subTest(start=start,interval=interval,ordinal=ordinal):
                        month=start.year*12+start.month-1+(ordinal-1)*interval
                        year,m=divmod(month,12)
                        oracle=None if year>9999 else date(year,m+1,min(start.day,monthrange(year,m+1)[1]))
                        index=1+(ordinal-1)*interval
                        delegated=None if index>100000 else Schedule(start,1,None).occurrence(index)
                        self.assertEqual(delegated,oracle)
        self.assertEqual(Schedule(date(2024,1,31),1,date(2024,2,29)).occurrence(2),date(2024,2,29))
        self.assertIsNone(Schedule(date(2024,1,31),1,date(2024,2,29)).occurrence(3))

    def test_no_tax_or_cash_in_initial_scope(self):
        normal=FUNCS['normalisasi_biaya_berulang58']
        self.assertIn("i->>'mode_bayar'IS DISTINCT FROM'terutang'",normal)
        self.assertIn("i->>'mode_pajak'IS DISTINCT FROM'tanpa_pajak'",normal)
        self.assertIn('hanya Bayar Nanti tanpa PPN',normal)
        output=FUNCS['_isian_biaya_berulang58']
        self.assertIn("'akun_kas',''",output)
        self.assertIn("'versi_pajak','','kredit_ppn',''",output)
        self.assertIn("p_tanggal+(i->>'tempo_hari')::integer",output)

    def test_pause_end_and_failure_never_advance_financial_ordinal(self):
        save=FUNCS['simpan_biaya_berulang58']
        self.assertIn("last_success>0",save)
        self.assertIn("Kejadian gagal tidak boleh dilewati",save)
        self.assertIn("terapkan_tertunda",save)
        self.assertIn("pending_day<today OR next_day<today",save)
        for name in('jalankan_biaya_berulang58','biaya_berulang_jatuh_tempo58'):
            body=FUNCS[name]
            self.assertRegex(body,r"coalesce\(max\([re]\.ordinal\),0\)\+1")
            self.assertIn("'berhasil'",body)
            self.assertIn("interval'5 minutes'",body)
        queue=FUNCS['biaya_berulang_jatuh_tempo58']
        self.assertIn("j.aktif AND j.aksi<>'hapus'",queue)
        self.assertIn('ORDER BY j.last_attempt ASC NULLS FIRST,j.hari,j.akar_id LIMIT p_batas',queue)
        self.assertNotIn('pengguna_id=a',queue)

    def test_history_and_origin_are_immutable_typed_pairs(self):
        self.assertIn("ARRAY['jadwal_biaya_berulang58','pelaksanaan_biaya_berulang58','asal_biaya_berulang58']",SQL)
        self.assertIn('UNIQUE(perusahaan_id,jadwal_akar_id,ordinal)',SQL)
        self.assertIn('REFERENCES lajur.draf_dokumen_biaya(perusahaan_id,id)',SQL)
        self.assertIn("WHERE jenis='berhasil'",SQL)
        self.assertIn('CREATE CONSTRAINT TRIGGER asal_biaya_berulang58_proof',SQL)
        self.assertEqual(SQL.count('DEFERRABLE INITIALLY DEFERRED FOR EACH ROW'),3)

    def test_deferred_proof_checks_real_expense_items_audit_anchors_and_ledger(self):
        proof=FUNCS['jaga_pelaksanaan_biaya_berulang58']
        for fragment in('lajur.draf_dokumen_biaya','lajur.posting_dokumen_biaya',
                         'lajur.audit_draf_dokumen_biaya','lajur.jangkar_item_biaya','lajur.baris_jurnal'):
            self.assertIn(fragment,proof)
        self.assertIn('NEW.snapshot IS DISTINCT FROM expected',proof)
        self.assertIn('actual_lines IS DISTINCT FROM expected_lines',proof)
        self.assertIn('Biaya Berulang tidak boleh melompati ordinal',proof)
        self.assertIn('Pelaksanaan gagal meninggalkan hasil Biaya sebagian',proof)

    def test_health_own_scope_does_not_change_global_automation41(self):
        health=FUNCS['catat_kesehatan_biaya_berulang58']
        self.assertIn("session_user<>'lajur_pilot_identity'",health)
        self.assertIn("p_mesin IS DISTINCT FROM'biaya58'",health)
        self.assertIn('lajur.kesehatan_biaya_berulang58',health)
        self.assertNotIn('kesehatan_otomasi41',SQL)
        self.assertIn("CREATE POLICY kesehatan_identity58",SQL)
        registry=FUNCS['registri_biaya_berulang58']
        self.assertIn("versi='0058_biaya_berulang'",registry)
        self.assertNotIn('jadwal_biaya_berulang58',registry)

    def test_no_output_creation_on_schedule_crud(self):
        body=FUNCS['simpan_biaya_berulang58']
        self.assertNotIn('simpan_draf_dokumen_biaya(',body)
        self.assertNotIn('posting_multibaris_biaya(',body)
        self.assertIn('INSERT INTO lajur.nomor_biaya_berulang58',body)
        self.assertIn('INSERT INTO lajur.jadwal_biaya_berulang58',body)

def baseline_body(name):
    """Rebuild exact applied bodies from committed SQL literals, without a DB."""
    migrations=BASE/'migrations'
    source=(migrations/'0045_dp_pemesanan.sql').read_text()
    if name=='validasi_request_stok26':
        source=(migrations/'0026_pembelian_barang.sql').read_text()
        return re.search(r'CREATE FUNCTION lajur.validasi_request_stok26\(.*?AS \$\$(.*?)\$\$;',source,re.S)[1]
    if name=='_kunci_request_transfer25':
        source=(migrations/'0026_pembelian_barang.sql').read_text()
        section=source.split("sig:='lajur._kunci_request_transfer25(uuid,uuid[])';",1)[1]
        body=re.search(r'new:=\$new26\$(.*?)\$new26\$;',section,re.S)[1]
        source=(migrations/'0029_konversi_produk.sql').read_text()
        section=source.split("to_regprocedure('lajur._kunci_request_transfer25(uuid,uuid[])');",1)[1]
        anchor=re.search(r'\$anchor\$(.*?)\$anchor\$',section,re.S)[1]
        replacement=re.search(r'\$replacement\$(.*?)\$replacement\$',section,re.S)[1]
        assert body.count(anchor)==1
        return body.replace(anchor,replacement)
    label='request_guard'if name=='kunci_request_biaya'else'posting_guard'
    section=re.search(r'DO \$'+label+r'45\$(.*?)END \$'+label+r'45\$;',source,re.S)[1]
    body=re.search(r'replacement:=\$body45\$(.*?)\$body45\$;',section,re.S)[1]
    for version,filename in((46,'0046_pengiriman.sql'),(53,'0053_penjualan_baca.sql')):
        source=(migrations/filename).read_text()
        section=re.search(r'DO \$'+label+str(version)+r'\$(.*?)END \$'+label+str(version)+r'\$;',source,re.S)[1]
        tag='anchor46'if version==46 else'a'
        anchor=re.search(r'anchor:=\$'+tag+r'\$(.*?)\$'+tag+r'\$;',section,re.S)[1]
        if version==46:
            replacement=re.search(r'replacement:=\$replacement46\$(.*?)\$replacement46\$;',section,re.S)[1]
        else:
            tail=re.search(r'\$b\$(.*?)\$b\$;',section,re.S)[1]
            replacement=('('if label=='posting_guard'else'')+anchor+tail
        assert body.count(anchor)==1
        body=body.replace(anchor,replacement)
    return body


class RecurringExpenseNamespaceSuccessor(unittest.TestCase):
    def test_pinned_four_surgical_deltas_match_actual_committed_baselines(self):
        import hashlib
        names={'request_namespace58':'kunci_request_biaya','posting_namespace58':'posting_draf',
               'stock_namespace58':'validasi_request_stok26','transfer_late58':'_kunci_request_transfer25'}
        for label,name in names.items():
            with self.subTest(name=name):
                part=re.search(r'DO \$'+label+r'\$(.*?)END \$'+label+r'\$;',SQL,re.S)[1]
                before=baseline_body(name)
                sha=lambda text:hashlib.sha256(text.encode()).hexdigest()
                expected_before=re.search(r"convert_to\(src,'UTF8'\)\),'hex'\)<>'([0-9a-f]{64})'",part)[1]
                expected_after=re.search(r"convert_to\(after_src,'UTF8'\)\),'hex'\)<>'([0-9a-f]{64})'",part)[1]
                self.assertEqual(sha(before),expected_before)
                anchors=dict(re.findall(r'a([0-9]+) text:=\$anchor58_[0-9]+\$(.*?)\$anchor58_[0-9]+\$;',part,re.S))
                replacements=dict(re.findall(r'r([0-9]+) text:=\$replacement58_[0-9]+\$(.*?)\$replacement58_[0-9]+\$;',part,re.S))
                after=before
                for key,anchor in anchors.items():
                    self.assertEqual(before.count(anchor),1)
                    after=after.replace(anchor,replacements[key])
                    self.assertIn("(length(src)-length(replace(src,a"+key+",'')))/length(a"+key+")<>1",part)
                self.assertEqual(sha(after),expected_after)
                self.assertIn("to_jsonb(p)-'prosrc'",part)
                self.assertIn("after_attrs IS DISTINCT FROM before_attrs",part)
                self.assertIn("p.proowner='lajur_pilot_owner'::regrole",part)
                self.assertIn("p.proconfig=ARRAY['search_path=pg_catalog']",part)

    def test_parent_guard_excludes_canonical_child_key_reservations(self):
        body=FUNCS['_parent_biaya_berulang58']
        self.assertIn('lajur.jadwal_biaya_berulang58',body)
        self.assertIn('lajur.pelaksanaan_biaya_berulang58',body)
        for other in('audit_draf_dokumen_biaya','posting_dokumen_biaya','save_key','post_key'):
            self.assertNotIn(other,body)
        for label in('request_namespace58','posting_namespace58','stock_namespace58'):
            part=re.search(r'DO \$'+label+r'\$(.*?)END \$'+label+r'\$;',SQL,re.S)[1]
            self.assertIn('lajur._parent_biaya_berulang58',part)

    def test_own_receipt_precedes_foreign_validation_and_unknown_freshness(self):
        for name in('simpan_biaya_berulang58','jalankan_biaya_berulang58'):
            body=FUNCS[name]
            bare=body.index('PERFORM lajur._kunci_nonce_biaya58')
            lookup=body.index('SELECT * INTO e')
            fresh=body.index('PERFORM lajur._awal_biaya_berulang58()')
            foreign=body.index('PERFORM lajur.validasi_request_stok26')
            barrier=body.index('PERFORM pg_advisory_xact_lock(7146095')
            self.assertLess(bare,lookup)
            self.assertLess(lookup,fresh)
            self.assertLess(fresh,foreign)
            self.assertLess(foreign,barrier)
            self.assertIn('RETURN ',body[lookup:fresh])
        bare=FUNCS['_kunci_nonce_biaya58']
        self.assertNotIn('lajur._parent_biaya_berulang58',bare)
        self.assertNotIn('lajur.kunci_request_biaya(',bare)
        self.assertIn('pg_advisory_xact_lock(7146071,h)',bare)

    def test_fresh_unknown_and_new_barrier_late_key_enforced(self):
        fresh=FUNCS['_awal_biaya_berulang58']
        self.assertIn('pg_current_xact_id_if_assigned()IS NOT NULL',fresh)
        self.assertIn("current_setting('transaction_read_only')<>'off'",fresh)
        self.assertIn('7146095',fresh)
        self.assertIn('7146095',FUNCS['_kunci_nonce_biaya58'])
        part=re.search(r'DO \$request_namespace58\$(.*?)END \$request_namespace58\$;',SQL,re.S)[1]
        self.assertIn('classid IN(7146072,7146081,7146095)',part)


if __name__=='__main__':
    unittest.main()
