import unittest
from unittest.mock import patch
from start import main, public_ca


class StartTest(unittest.TestCase):
    def test_port_wajib_dan_tidak_menerima_perintah(self):
        for value in ('', '0', '65536', '1;echo x'):
            with self.subTest(value=value), patch.dict('os.environ', {'PORT': value}, clear=True):
                with self.assertRaises(SystemExit):
                    main()

    def test_port_dipakai_tanpa_shell(self):
        with patch.dict('os.environ', {'PORT': '8080', 'LAJUR_DB_CA_PEM':'synthetic'}, clear=True), patch('start.public_ca', return_value='/tmp/fixture-ca'), patch('os.execvp') as execute:
            main()
        self.assertEqual(execute.call_args.args[1][-1], '8080')

    def test_ca_wajib_dan_satu_sertifikat(self):
        for value in (None, '', 'bukan sertifikat', 'x'*16385):
            with self.subTest(value=value), self.assertRaises(ValueError):
                public_ca(value)
        with patch.dict('os.environ', {'PORT':'8080'}, clear=True), patch('os.execvp') as execute:
            with self.assertRaises(SystemExit):
                main()
            execute.assert_not_called()
