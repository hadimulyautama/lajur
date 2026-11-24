import unittest
from unittest.mock import patch
from start import main


class StartTest(unittest.TestCase):
    def test_port_wajib_dan_tidak_menerima_perintah(self):
        for value in ('', '0', '65536', '1;echo x'):
            with self.subTest(value=value), patch.dict('os.environ', {'PORT': value}, clear=True):
                with self.assertRaises(SystemExit):
                    main()

    def test_port_dipakai_tanpa_shell(self):
        with patch.dict('os.environ', {'PORT': '8080'}, clear=True), patch('os.execvp') as execute:
            main()
        self.assertEqual(execute.call_args.args[1][-1], '8080')
