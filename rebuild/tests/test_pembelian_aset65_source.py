"""Guards for deterministic extraction of the existing canonical writers."""
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
from aset64_source import definition
from pembelian_aset65_source import replacement_functions


class CanonicalSourceExtraction(unittest.TestCase):
    def test_quoted_function_name_is_not_a_definition(self):
        source = "SELECT 'CREATE OR REPLACE FUNCTION lajur.example(';\n" + (
            'CREATE FUNCTION lajur.example()RETURNS void LANGUAGE plpgsql AS $$'
            'BEGIN RETURN;END $$;')
        extracted = definition(source, 'example')
        self.assertTrue(extracted.startswith('CREATE OR REPLACE FUNCTION lajur.example()'))
        self.assertNotIn("SELECT '", extracted)

    def test_real_numbering_definition_not_the_legacy_clone_literal(self):
        functions = replacement_functions()
        number = functions['_sumber_nomor_jurnal37(uuid,uuid)']
        self.assertTrue(number.startswith(
            'CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)'))
        self.assertNotIn('END $clone_source62$', number)
        self.assertIn('lajur._sumber_jurnal61_aset62(p_perusahaan,p_jurnal)', number)
        self.assertIn('group_event', number)


if __name__ == '__main__':
    unittest.main()
