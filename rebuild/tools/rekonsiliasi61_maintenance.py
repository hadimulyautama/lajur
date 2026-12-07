"""Fail-closed0061 adapter over the frozen0060 four-sequence maintenance engine.

Only the root-approved final0061 contract may fill the placeholders below.
No database, fixture or deployment is created when importing this module.
"""
import hashlib
import json
import os
import pathlib
import re
import signal
import sys
import types

CODE = pathlib.Path('/var/lib/postgresql/lajur-release-rekonsiliasi61/code')
DEPENDENCY60_SHA = 'e5f5154980ad52b95fe2e9463d484bbe92c99d99621da9d98f0855b1057a2930'
INHERITED69_SHA = '8b928c44bc94eafc86320e6f8792cd52e19de31b2d27275ef4875b0bc770afec'
CORE_SHA = '50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
BACKUP4_SHA = '435aec67cfb00fd0d2aa87dcdfbbfb43a36dfa092cf78af16937fb7828dcdc17'
SCOPE = {'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476',
         'RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b',
         'RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6',
         'RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume',
         'RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql',
         'PGDATA':'/var/lib/postgresql/18/docker'}
SOURCE_MODULE = ['0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb']
SOURCE_TABLE_COUNT = 142
SOURCE_REGISTRY_COUNT = 57
SOURCE_CORE_CATALOG = '0fe37d6d51fc333a25c49cecd8627052c722fb50b5f8d43f05820e45cd7da60f'
SEQUENCES = frozenset(('audit_draf_id_seq','audit_rekening_id_seq','pajak_nomor_seq',
                       'peristiwa_penjualan47_ordinal_seq'))

# Native61 source/schema policy reviewed against exact SQL and metadata.
# Provenance: runtime sre-contract61/POLICY61-REVIEW.json; not operator rehearsal.
# Domain feature commit below does not claim whole integration QA.
MODULE = ['0061_rekonsiliasi_bank_manual', 'bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53']
CONTRACT_MODULE = 'app.rekonsiliasi_bank_startup61'
REVIEWED_FEATURE_SHA = '084ce3c63d93634a2b6efd779449721c0bb8d65d'
CATALOG61 = '7386c47ff58a6c0c4fabf8ac2bb0a2fb1531fdd0ee635b049ac2647487802784'
SYSTEM_AFTER61 = '99c3108b6bbc576f8a4edb0011cb2b598b4c7100ab572bf70f7d13c07ca12766'
CORE_AFTER61 = 'd44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
SQL_RENDER_SHA = 'e52261ef656798785ac224e0ab3d9d1b797fdec2df6295be9476955010a848bc'
METADATA_60_SHA = '87106988088d7a21fe9b149586839ccd09f04718f1e867306ccd8c6a0c5a1ccd'
SCHEMA_POLICY_SHA = 'c05fb8cd8e81ca53c4f7d232b34a49832c2ec07670181f609855ea2e44324b31'
NEW_TABLES = frozenset({'kas_bank_alokasi',
           'kas_bank_baris_bank',
           'kas_bank_bukti_peristiwa',
           'kas_bank_cocok',
           'kas_bank_nomor',
           'kas_bank_peristiwa',
           'kas_bank_permintaan',
           'kas_bank_revisi'})
NEW_TABLE_STATES = {'kas_bank_alokasi': {'count': 0,
                      'order': 'PK',
                      'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
 'kas_bank_baris_bank': {'count': 0,
                         'order': 'PK',
                         'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
 'kas_bank_bukti_peristiwa': {'count': 0,
                              'order': 'PK',
                              'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
 'kas_bank_cocok': {'count': 0,
                    'order': 'PK',
                    'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
 'kas_bank_nomor': {'count': 0,
                    'order': 'PK',
                    'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
 'kas_bank_peristiwa': {'count': 0,
                        'order': 'PK',
                        'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
 'kas_bank_permintaan': {'count': 0,
                         'order': 'PK',
                         'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
 'kas_bank_revisi': {'count': 0,
                     'order': 'PK',
                     'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}}
REPLACED_FUNCTIONS = frozenset()
ADDED_DEFINITIONS = [['column', 'kas_bank_alokasi.akun', [2, 'text', True, '', '', None]],
 ['column', 'kas_bank_alokasi.baris_bank_id', [4, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_alokasi.cocok_id', [3, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_alokasi.jumlah_minor', [7, 'bigint', True, '', '', None]],
 ['column', 'kas_bank_alokasi.jurnal_id', [5, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_alokasi.perusahaan_id', [1, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_alokasi.urutan', [6, 'integer', True, '', '', None]],
 ['column', 'kas_bank_alokasi_bank.baris_bank_id', [2, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_alokasi_bank.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_alokasi_jurnal.jurnal_id', [2, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_alokasi_jurnal.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_alokasi_jurnal.urutan', [3, 'integer', False, '', '', None]],
 ['column', 'kas_bank_alokasi_pkey.baris_bank_id', [3, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_alokasi_pkey.cocok_id', [2, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_alokasi_pkey.jurnal_id', [4, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_alokasi_pkey.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_alokasi_pkey.urutan', [5, 'integer', False, '', '', None]],
 ['column', 'kas_bank_baris_akun.akun', [2, 'text', False, '', '', None]],
 ['column', 'kas_bank_baris_akun.dibuat_pada', [4, 'timestamp with time zone', False, '', '', None]],
 ['column', 'kas_bank_baris_akun.id', [5, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_baris_akun.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_baris_akun.tanggal', [3, 'date', False, '', '', None]],
 ['column', 'kas_bank_baris_bank.akun', [3, 'text', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.deskripsi', [9, 'text', True, '', '', None]],
 ['column',
  'kas_bank_baris_bank.dibuat_pada',
  [13, 'timestamp with time zone', True, '', '', 'clock_timestamp()']],
 ['column', 'kas_bank_baris_bank.id', [2, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.jumlah_minor', [5, 'bigint', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.mata_uang', [6, 'text', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.nomor', [14, 'text', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.pengguna_id', [10, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.perusahaan_id', [1, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.prinsipal', [11, 'name', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.prinsipal_oid', [12, 'oid', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.referensi', [8, 'text', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.sumber', [7, 'text', True, '', '', None]],
 ['column', 'kas_bank_baris_bank.tanggal', [4, 'date', True, '', '', None]],
 ['column', 'kas_bank_baris_bank_perusahaan_id_akun_id_key.akun', [2, 'text', False, '', '', None]],
 ['column', 'kas_bank_baris_bank_perusahaan_id_akun_id_key.id', [3, 'uuid', False, '', '', None]],
 ['column',
  'kas_bank_baris_bank_perusahaan_id_akun_id_key.perusahaan_id',
  [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_baris_bank_perusahaan_id_nomor_key.nomor', [2, 'text', False, '', '', None]],
 ['column',
  'kas_bank_baris_bank_perusahaan_id_nomor_key.perusahaan_id',
  [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_baris_bank_pkey.id', [2, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_baris_bank_pkey.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa.aksi', [5, 'text', True, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa.akun', [2, 'text', True, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa.alasan', [6, 'text', True, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa.asal_id', [3, 'uuid', True, '', '', None]],
 ['column',
  'kas_bank_bukti_peristiwa.dibuat_pada',
  [10, 'timestamp with time zone', True, '', '', 'clock_timestamp()']],
 ['column', 'kas_bank_bukti_peristiwa.pengganti_id', [4, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa.pengguna_id', [7, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa.perusahaan_id', [1, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa.prinsipal', [8, 'name', True, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa.prinsipal_oid', [9, 'oid', True, '', '', None]],
 ['column',
  'kas_bank_bukti_peristiwa_perusahaan_id_pengganti_id_key.pengganti_id',
  [2, 'uuid', False, '', '', None]],
 ['column',
  'kas_bank_bukti_peristiwa_perusahaan_id_pengganti_id_key.perusahaan_id',
  [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa_pkey.asal_id', [2, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_bukti_peristiwa_pkey.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_cocok.akun', [3, 'text', True, '', '', None]],
 ['column', 'kas_bank_cocok.catatan', [5, 'text', True, '', '', None]],
 ['column', 'kas_bank_cocok.id', [2, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_cocok.nomor', [4, 'text', True, '', '', None]],
 ['column', 'kas_bank_cocok.perusahaan_id', [1, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_cocok_perusahaan_id_akun_id_key.akun', [2, 'text', False, '', '', None]],
 ['column', 'kas_bank_cocok_perusahaan_id_akun_id_key.id', [3, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_cocok_perusahaan_id_akun_id_key.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_cocok_perusahaan_id_nomor_key.nomor', [2, 'text', False, '', '', None]],
 ['column', 'kas_bank_cocok_perusahaan_id_nomor_key.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_cocok_pkey.id', [2, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_cocok_pkey.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_nomor.jenis', [3, 'text', True, '', '', None]],
 ['column', 'kas_bank_nomor.perusahaan_id', [1, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_nomor.tahun', [2, 'integer', True, '', '', None]],
 ['column', 'kas_bank_nomor.terakhir', [4, 'bigint', True, '', '', None]],
 ['column', 'kas_bank_nomor_pkey.jenis', [3, 'text', False, '', '', None]],
 ['column', 'kas_bank_nomor_pkey.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_nomor_pkey.tahun', [2, 'integer', False, '', '', None]],
 ['column', 'kas_bank_peristiwa.aksi', [4, 'text', True, '', '', None]],
 ['column', 'kas_bank_peristiwa.alasan', [5, 'text', True, '', '', None]],
 ['column', 'kas_bank_peristiwa.cocok_id', [2, 'uuid', True, '', '', None]],
 ['column',
  'kas_bank_peristiwa.dibuat_pada',
  [9, 'timestamp with time zone', True, '', '', 'clock_timestamp()']],
 ['column', 'kas_bank_peristiwa.pengguna_id', [6, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_peristiwa.perusahaan_id', [1, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_peristiwa.prinsipal', [7, 'name', True, '', '', None]],
 ['column', 'kas_bank_peristiwa.prinsipal_oid', [8, 'oid', True, '', '', None]],
 ['column', 'kas_bank_peristiwa.versi', [3, 'integer', True, '', '', None]],
 ['column', 'kas_bank_peristiwa_pkey.cocok_id', [2, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_peristiwa_pkey.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_peristiwa_pkey.versi', [3, 'integer', False, '', '', None]],
 ['column', 'kas_bank_permintaan.aksi', [4, 'text', True, '', '', None]],
 ['column', 'kas_bank_permintaan.akun', [3, 'text', True, '', '', None]],
 ['column',
  'kas_bank_permintaan.dibuat_pada',
  [10, 'timestamp with time zone', True, '', '', 'clock_timestamp()']],
 ['column', 'kas_bank_permintaan.hasil', [9, 'jsonb', True, '', '', None]],
 ['column', 'kas_bank_permintaan.kunci', [2, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_permintaan.pengguna_id', [5, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_permintaan.perusahaan_id', [1, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_permintaan.prinsipal', [6, 'name', True, '', '', None]],
 ['column', 'kas_bank_permintaan.prinsipal_oid', [7, 'oid', True, '', '', None]],
 ['column', 'kas_bank_permintaan.sha256', [8, 'text', True, '', '', None]],
 ['column', 'kas_bank_permintaan_pkey.kunci', [2, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_permintaan_pkey.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['column', 'kas_bank_revisi.akun', [2, 'text', True, '', '', None]],
 ['column', 'kas_bank_revisi.perusahaan_id', [1, 'uuid', True, '', '', None]],
 ['column', 'kas_bank_revisi.revisi', [3, 'integer', True, '', '', '0']],
 ['column', 'kas_bank_revisi_pkey.akun', [2, 'text', False, '', '', None]],
 ['column', 'kas_bank_revisi_pkey.perusahaan_id', [1, 'uuid', False, '', '', None]],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_akun_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL akun']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_baris_bank_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL baris_bank_id']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_cocok_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL cocok_id']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_jumlah_minor_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (jumlah_minor >= 1 AND jumlah_minor <= '100000000000000'::bigint)"]],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_jumlah_minor_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL jumlah_minor']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_jurnal_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL jurnal_id']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_jurnal_id_perusahaan_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (jurnal_id, perusahaan_id) REFERENCES lajur.jurnal(id, perusahaan_id)']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_jurnal_id_urutan_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (jurnal_id, urutan) REFERENCES lajur.baris_jurnal(jurnal_id, urutan)']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_perusahaan_id_akun_baris_bank_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, akun, baris_bank_id) REFERENCES '
   'lajur.kas_bank_baris_bank(perusahaan_id, akun, id)']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_perusahaan_id_akun_cocok_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, akun, cocok_id) REFERENCES lajur.kas_bank_cocok(perusahaan_id, akun, '
   'id)']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_perusahaan_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL perusahaan_id']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_pkey',
  ['p',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'PRIMARY KEY (perusahaan_id, cocok_id, baris_bank_id, jurnal_id, urutan)']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_urutan_check',
  ['c', False, False, True, True, False, True, 0, False, 'CHECK (urutan > 0)']],
 ['constraint',
  'kas_bank_alokasi.kas_bank_alokasi_urutan_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL urutan']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_akun_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL akun']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (nomor ~ '^BB-[0-9]{4}-[0-9]{6,12}$'::text AND split_part(nomor, '-'::text, "
   '2)::integer::numeric = EXTRACT(year FROM tanggal))']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_deskripsi_check',
  ['c', False, False, True, True, False, True, 0, False, 'CHECK (length(deskripsi) <= 480)']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_deskripsi_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL deskripsi']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_dibuat_pada_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL dibuat_pada']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL id']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_jumlah_minor_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (jumlah_minor <> 0 AND abs(jumlah_minor) <= '100000000000000'::bigint)"]],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_jumlah_minor_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL jumlah_minor']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_mata_uang_check',
  ['c', False, False, True, True, False, True, 0, False, "CHECK (mata_uang = 'IDR'::text)"]],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_mata_uang_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL mata_uang']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_nomor_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL nomor']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_pengguna_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (pengguna_id) REFERENCES lajur.pengguna(id)']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_pengguna_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL pengguna_id']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_perusahaan_id_akun_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, akun) REFERENCES lajur.rekening(perusahaan_id, kode)']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_perusahaan_id_akun_id_key',
  ['u', False, False, True, True, True, True, 0, False, 'UNIQUE (perusahaan_id, akun, id)']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_perusahaan_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id) REFERENCES lajur.perusahaan(id)']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_perusahaan_id_nomor_key',
  ['u', False, False, True, True, True, True, 0, False, 'UNIQUE (perusahaan_id, nomor)']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_perusahaan_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL perusahaan_id']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_pkey',
  ['p', False, False, True, True, True, True, 0, False, 'PRIMARY KEY (perusahaan_id, id)']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_prinsipal_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL prinsipal']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_prinsipal_oid_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL prinsipal_oid']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_referensi_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   'CHECK (length(btrim(referensi)) >= 1 AND length(btrim(referensi)) <= 200)']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_referensi_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL referensi']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_sumber_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (sumber = 'bank_statement_manual'::text)"]],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_sumber_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL sumber']],
 ['constraint',
  'kas_bank_baris_bank.kas_bank_baris_bank_tanggal_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL tanggal']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_aksi_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (aksi = ANY (ARRAY['batal'::text, 'koreksi'::text]))"]],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_aksi_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL aksi']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_akun_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL akun']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_alasan_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   'CHECK (length(btrim(alasan)) >= 1 AND length(btrim(alasan)) <= 480 AND alasan !~ '
   "'[[:cntrl:]]'::text)"]],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_alasan_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL alasan']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_asal_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL asal_id']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK ((aksi = 'koreksi'::text) = (pengganti_id IS NOT NULL))"]],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_check1',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   'CHECK (asal_id IS DISTINCT FROM pengganti_id)']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_dibuat_pada_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL dibuat_pada']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_pengguna_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (pengguna_id) REFERENCES lajur.pengguna(id)']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_pengguna_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL pengguna_id']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_perusahaan_id_akun_asal_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, akun, asal_id) REFERENCES lajur.kas_bank_baris_bank(perusahaan_id, '
   'akun, id)']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_perusahaan_id_akun_pengganti_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, akun, pengganti_id) REFERENCES lajur.kas_bank_baris_bank(perusahaan_id, '
   'akun, id)']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_perusahaan_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL perusahaan_id']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_perusahaan_id_pengganti_id_key',
  ['u', False, False, True, True, True, True, 0, False, 'UNIQUE (perusahaan_id, pengganti_id)']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_pkey',
  ['p', False, False, True, True, True, True, 0, False, 'PRIMARY KEY (perusahaan_id, asal_id)']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_prinsipal_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL prinsipal']],
 ['constraint',
  'kas_bank_bukti_peristiwa.kas_bank_bukti_peristiwa_prinsipal_oid_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL prinsipal_oid']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_akun_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL akun']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_catatan_check',
  ['c', False, False, True, True, False, True, 0, False, 'CHECK (length(catatan) <= 480)']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_catatan_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL catatan']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL id']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_nomor_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (nomor ~ '^RC-[0-9]{4}-[0-9]{6,12}$'::text)"]],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_nomor_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL nomor']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_perusahaan_id_akun_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, akun) REFERENCES lajur.rekening(perusahaan_id, kode)']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_perusahaan_id_akun_id_key',
  ['u', False, False, True, True, True, True, 0, False, 'UNIQUE (perusahaan_id, akun, id)']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_perusahaan_id_nomor_key',
  ['u', False, False, True, True, True, True, 0, False, 'UNIQUE (perusahaan_id, nomor)']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_perusahaan_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL perusahaan_id']],
 ['constraint',
  'kas_bank_cocok.kas_bank_cocok_pkey',
  ['p', False, False, True, True, True, True, 0, False, 'PRIMARY KEY (perusahaan_id, id)']],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_jenis_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (jenis = ANY (ARRAY['BB'::text, 'RC'::text]))"]],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_jenis_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL jenis']],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_perusahaan_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id) REFERENCES lajur.perusahaan(id)']],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_perusahaan_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL perusahaan_id']],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_pkey',
  ['p', False, False, True, True, True, True, 0, False, 'PRIMARY KEY (perusahaan_id, tahun, jenis)']],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_tahun_check',
  ['c', False, False, True, True, False, True, 0, False, 'CHECK (tahun >= 1900 AND tahun <= 9999)']],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_tahun_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL tahun']],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_terakhir_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (terakhir >= 1 AND terakhir <= '999999999999'::bigint)"]],
 ['constraint',
  'kas_bank_nomor.kas_bank_nomor_terakhir_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL terakhir']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_aksi_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (aksi = ANY (ARRAY['cocok'::text, 'batal'::text]))"]],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_aksi_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL aksi']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_alasan_check',
  ['c', False, False, True, True, False, True, 0, False, 'CHECK (length(alasan) <= 480)']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_alasan_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL alasan']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_check',
  ['c',
   False,
   False,
   True,
   True,
   False,
   True,
   0,
   False,
   "CHECK (versi = 1 AND aksi = 'cocok'::text OR versi = 2 AND aksi = 'batal'::text AND "
   'length(btrim(alasan)) > 0)']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_cocok_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL cocok_id']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_dibuat_pada_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL dibuat_pada']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_pengguna_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (pengguna_id) REFERENCES lajur.pengguna(id)']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_pengguna_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL pengguna_id']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_perusahaan_id_cocok_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, cocok_id) REFERENCES lajur.kas_bank_cocok(perusahaan_id, id)']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_perusahaan_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL perusahaan_id']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_pkey',
  ['p', False, False, True, True, True, True, 0, False, 'PRIMARY KEY (perusahaan_id, cocok_id, versi)']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_prinsipal_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL prinsipal']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_prinsipal_oid_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL prinsipal_oid']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_versi_check',
  ['c', False, False, True, True, False, True, 0, False, 'CHECK (versi = ANY (ARRAY[1, 2]))']],
 ['constraint',
  'kas_bank_peristiwa.kas_bank_peristiwa_versi_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL versi']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_aksi_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL aksi']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_akun_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL akun']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_dibuat_pada_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL dibuat_pada']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_hasil_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL hasil']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_kunci_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL kunci']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_pengguna_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (pengguna_id) REFERENCES lajur.pengguna(id)']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_pengguna_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL pengguna_id']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_perusahaan_id_akun_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, akun) REFERENCES lajur.rekening(perusahaan_id, kode)']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_perusahaan_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL perusahaan_id']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_pkey',
  ['p', False, False, True, True, True, True, 0, False, 'PRIMARY KEY (perusahaan_id, kunci)']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_prinsipal_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL prinsipal']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_prinsipal_oid_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL prinsipal_oid']],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_sha256_check',
  ['c', False, False, True, True, False, True, 0, False, "CHECK (sha256 ~ '^[0-9a-f]{64}$'::text)"]],
 ['constraint',
  'kas_bank_permintaan.kas_bank_permintaan_sha256_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL sha256']],
 ['constraint',
  'kas_bank_revisi.kas_bank_revisi_akun_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL akun']],
 ['constraint',
  'kas_bank_revisi.kas_bank_revisi_perusahaan_id_akun_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id, akun) REFERENCES lajur.rekening(perusahaan_id, kode)']],
 ['constraint',
  'kas_bank_revisi.kas_bank_revisi_perusahaan_id_fkey',
  ['f',
   False,
   False,
   True,
   True,
   True,
   True,
   0,
   False,
   'FOREIGN KEY (perusahaan_id) REFERENCES lajur.perusahaan(id)']],
 ['constraint',
  'kas_bank_revisi.kas_bank_revisi_perusahaan_id_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL perusahaan_id']],
 ['constraint',
  'kas_bank_revisi.kas_bank_revisi_pkey',
  ['p', False, False, True, True, True, True, 0, False, 'PRIMARY KEY (perusahaan_id, akun)']],
 ['constraint',
  'kas_bank_revisi.kas_bank_revisi_revisi_check',
  ['c', False, False, True, True, False, True, 0, False, 'CHECK (revisi >= 0)']],
 ['constraint',
  'kas_bank_revisi.kas_bank_revisi_revisi_not_null',
  ['n', False, False, True, True, False, True, 0, False, 'NOT NULL revisi']],
 ['function',
  '_kas_bank_mulai7(p_key uuid, p_akun text, p_aksi text, p_data jsonb, p_revisi integer)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '29c36a2132da7b7ac88c59553f426c11']],
 ['function',
  '_kas_bank_nomor7(t uuid, d date, k text)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '24eacdd6e7a676b086626dde48c46445']],
 ['function',
  '_kas_bank_periode7(p_tenant uuid, p_tanggal date)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '0221792eaa338a278dca661d87bfc137']],
 ['function',
  '_kas_bank_selesai7(p_key uuid, p_akun text, p_aksi text, p_data jsonb, p_hasil jsonb)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '7bb39915d40b9c1c574c8064989486c7']],
 ['function',
  '_kas_bank_tulis_bukti7(p jsonb)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '57a8faba22d179d2e4165af84a212bab']],
 ['function',
  'kas_bank_batal7(p_key uuid, p_revisi integer, p jsonb)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], 'cca6edc52eb9e6eb551306f595fc0214']],
 ['function',
  'kas_bank_bukti_ubah7(p_key uuid, p_revisi integer, p jsonb)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '8e14649ee5f166f4f9bbf26fb1308afe']],
 ['function',
  'kas_bank_cocok7(p_key uuid, p_revisi integer, p jsonb)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], 'd3f55d6fb2daf847e7605ede6bb6d72d']],
 ['function',
  'kas_bank_jaga_induk7()',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '3e0d1aae14254fbaf99b2eb77e9a44dd']],
 ['function',
  'kas_bank_manual7(p_key uuid, p_revisi integer, p jsonb)',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '91a4a590883959407975efbad781db67']],
 ['function',
  'registri_rekonsiliasi_bank61()',
  ['lajur_pilot_owner', True, ['search_path=pg_catalog'], '904555afcbf342ff85ced0111f0c4fe7']],
 ['index',
  'kas_bank_alokasi_bank',
  ['CREATE INDEX kas_bank_alokasi_bank ON lajur.kas_bank_alokasi USING btree (perusahaan_id, '
   'baris_bank_id)']],
 ['index',
  'kas_bank_alokasi_jurnal',
  ['CREATE INDEX kas_bank_alokasi_jurnal ON lajur.kas_bank_alokasi USING btree (perusahaan_id, '
   'jurnal_id, urutan)']],
 ['index',
  'kas_bank_alokasi_pkey',
  ['CREATE UNIQUE INDEX kas_bank_alokasi_pkey ON lajur.kas_bank_alokasi USING btree (perusahaan_id, '
   'cocok_id, baris_bank_id, jurnal_id, urutan)']],
 ['index',
  'kas_bank_baris_akun',
  ['CREATE INDEX kas_bank_baris_akun ON lajur.kas_bank_baris_bank USING btree (perusahaan_id, akun, '
   'tanggal, dibuat_pada, id)']],
 ['index',
  'kas_bank_baris_bank_perusahaan_id_akun_id_key',
  ['CREATE UNIQUE INDEX kas_bank_baris_bank_perusahaan_id_akun_id_key ON lajur.kas_bank_baris_bank '
   'USING btree (perusahaan_id, akun, id)']],
 ['index',
  'kas_bank_baris_bank_perusahaan_id_nomor_key',
  ['CREATE UNIQUE INDEX kas_bank_baris_bank_perusahaan_id_nomor_key ON lajur.kas_bank_baris_bank USING '
   'btree (perusahaan_id, nomor)']],
 ['index',
  'kas_bank_baris_bank_pkey',
  ['CREATE UNIQUE INDEX kas_bank_baris_bank_pkey ON lajur.kas_bank_baris_bank USING btree '
   '(perusahaan_id, id)']],
 ['index',
  'kas_bank_bukti_peristiwa_perusahaan_id_pengganti_id_key',
  ['CREATE UNIQUE INDEX kas_bank_bukti_peristiwa_perusahaan_id_pengganti_id_key ON '
   'lajur.kas_bank_bukti_peristiwa USING btree (perusahaan_id, pengganti_id)']],
 ['index',
  'kas_bank_bukti_peristiwa_pkey',
  ['CREATE UNIQUE INDEX kas_bank_bukti_peristiwa_pkey ON lajur.kas_bank_bukti_peristiwa USING btree '
   '(perusahaan_id, asal_id)']],
 ['index',
  'kas_bank_cocok_perusahaan_id_akun_id_key',
  ['CREATE UNIQUE INDEX kas_bank_cocok_perusahaan_id_akun_id_key ON lajur.kas_bank_cocok USING btree '
   '(perusahaan_id, akun, id)']],
 ['index',
  'kas_bank_cocok_perusahaan_id_nomor_key',
  ['CREATE UNIQUE INDEX kas_bank_cocok_perusahaan_id_nomor_key ON lajur.kas_bank_cocok USING btree '
   '(perusahaan_id, nomor)']],
 ['index',
  'kas_bank_cocok_pkey',
  ['CREATE UNIQUE INDEX kas_bank_cocok_pkey ON lajur.kas_bank_cocok USING btree (perusahaan_id, id)']],
 ['index',
  'kas_bank_nomor_pkey',
  ['CREATE UNIQUE INDEX kas_bank_nomor_pkey ON lajur.kas_bank_nomor USING btree (perusahaan_id, tahun, '
   'jenis)']],
 ['index',
  'kas_bank_peristiwa_pkey',
  ['CREATE UNIQUE INDEX kas_bank_peristiwa_pkey ON lajur.kas_bank_peristiwa USING btree (perusahaan_id, '
   'cocok_id, versi)']],
 ['index',
  'kas_bank_permintaan_pkey',
  ['CREATE UNIQUE INDEX kas_bank_permintaan_pkey ON lajur.kas_bank_permintaan USING btree '
   '(perusahaan_id, kunci)']],
 ['index',
  'kas_bank_revisi_pkey',
  ['CREATE UNIQUE INDEX kas_bank_revisi_pkey ON lajur.kas_bank_revisi USING btree (perusahaan_id, '
   'akun)']],
 ['policy',
  'kas_bank_alokasi.tenant',
  ['PERMISSIVE',
   ['public'],
   'ALL',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))']],
 ['policy',
  'kas_bank_baris_bank.tenant',
  ['PERMISSIVE',
   ['public'],
   'ALL',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))']],
 ['policy',
  'kas_bank_bukti_peristiwa.tenant',
  ['PERMISSIVE',
   ['public'],
   'ALL',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))']],
 ['policy',
  'kas_bank_cocok.tenant',
  ['PERMISSIVE',
   ['public'],
   'ALL',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))']],
 ['policy',
  'kas_bank_nomor.tenant',
  ['PERMISSIVE',
   ['public'],
   'ALL',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))']],
 ['policy',
  'kas_bank_peristiwa.tenant',
  ['PERMISSIVE',
   ['public'],
   'ALL',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))']],
 ['policy',
  'kas_bank_permintaan.tenant',
  ['PERMISSIVE',
   ['public'],
   'ALL',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))']],
 ['policy',
  'kas_bank_revisi.tenant',
  ['PERMISSIVE',
   ['public'],
   'ALL',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))',
   '(perusahaan_id = ( SELECT konteks.perusahaan_id\n'
   '   FROM lajur.konteks() konteks(pengguna_id, perusahaan_id)))']],
 ['table', 'kas_bank_alokasi', ['lajur_pilot_owner', True, True, None]],
 ['table', 'kas_bank_baris_bank', ['lajur_pilot_owner', True, True, None]],
 ['table', 'kas_bank_bukti_peristiwa', ['lajur_pilot_owner', True, True, None]],
 ['table', 'kas_bank_cocok', ['lajur_pilot_owner', True, True, None]],
 ['table', 'kas_bank_nomor', ['lajur_pilot_owner', True, True, None]],
 ['table', 'kas_bank_peristiwa', ['lajur_pilot_owner', True, True, None]],
 ['table', 'kas_bank_permintaan', ['lajur_pilot_owner', True, True, None]],
 ['table', 'kas_bank_revisi', ['lajur_pilot_owner', True, True, None]],
 ['trigger',
  'kas_bank_alokasi.immutable',
  ['O',
   'CREATE TRIGGER immutable BEFORE DELETE OR UPDATE OR TRUNCATE ON lajur.kas_bank_alokasi FOR EACH '
   'STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()']],
 ['trigger',
  'kas_bank_baris_bank.immutable',
  ['O',
   'CREATE TRIGGER immutable BEFORE DELETE OR UPDATE OR TRUNCATE ON lajur.kas_bank_baris_bank FOR EACH '
   'STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()']],
 ['trigger',
  'kas_bank_bukti_peristiwa.immutable',
  ['O',
   'CREATE TRIGGER immutable BEFORE DELETE OR UPDATE OR TRUNCATE ON lajur.kas_bank_bukti_peristiwa FOR '
   'EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()']],
 ['trigger',
  'kas_bank_cocok.immutable',
  ['O',
   'CREATE TRIGGER immutable BEFORE DELETE OR UPDATE OR TRUNCATE ON lajur.kas_bank_cocok FOR EACH '
   'STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()']],
 ['trigger',
  'kas_bank_peristiwa.immutable',
  ['O',
   'CREATE TRIGGER immutable BEFORE DELETE OR UPDATE OR TRUNCATE ON lajur.kas_bank_peristiwa FOR EACH '
   'STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()']],
 ['trigger',
  'kas_bank_permintaan.immutable',
  ['O',
   'CREATE TRIGGER immutable BEFORE DELETE OR UPDATE OR TRUNCATE ON lajur.kas_bank_permintaan FOR EACH '
   'STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()']],
 ['trigger',
  'rekening.kas_bank_jaga_induk7',
  ['O',
   'CREATE TRIGGER kas_bank_jaga_induk7 BEFORE INSERT OR UPDATE ON lajur.rekening FOR EACH ROW EXECUTE '
   'FUNCTION lajur.kas_bank_jaga_induk7()']]]
ADDED_ACL = [['function',
  '_kas_bank_mulai7(p_key uuid, p_akun text, p_aksi text, p_data jsonb, p_revisi integer)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  '_kas_bank_nomor7(t uuid, d date, k text)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  '_kas_bank_periode7(p_tenant uuid, p_tanggal date)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  '_kas_bank_selesai7(p_key uuid, p_akun text, p_aksi text, p_data jsonb, p_hasil jsonb)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  '_kas_bank_tulis_bukti7(p jsonb)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_batal7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_a',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_batal7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_b',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_batal7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_bukti_ubah7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_a',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_bukti_ubah7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_b',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_bukti_ubah7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_cocok7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_a',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_cocok7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_b',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_cocok7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function', 'kas_bank_jaga_induk7()', 'lajur_pilot_owner', 'lajur_pilot_owner', 'EXECUTE', False],
 ['function',
  'kas_bank_manual7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_a',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_manual7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_b',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'kas_bank_manual7(p_key uuid, p_revisi integer, p jsonb)',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function', 'registri_rekonsiliasi_bank61()', 'lajur_pilot_a', 'lajur_pilot_owner', 'EXECUTE', False],
 ['function', 'registri_rekonsiliasi_bank61()', 'lajur_pilot_b', 'lajur_pilot_owner', 'EXECUTE', False],
 ['function',
  'registri_rekonsiliasi_bank61()',
  'lajur_pilot_identity',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['function',
  'registri_rekonsiliasi_bank61()',
  'lajur_pilot_owner',
  'lajur_pilot_owner',
  'EXECUTE',
  False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_a', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_b', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'DELETE', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'INSERT', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'MAINTAIN', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'REFERENCES', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRIGGER', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRUNCATE', False],
 ['relation', 'kas_bank_alokasi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'UPDATE', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_a', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_b', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_owner', 'lajur_pilot_owner', 'DELETE', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_owner', 'lajur_pilot_owner', 'INSERT', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_owner', 'lajur_pilot_owner', 'MAINTAIN', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_owner', 'lajur_pilot_owner', 'REFERENCES', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_owner', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRIGGER', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRUNCATE', False],
 ['relation', 'kas_bank_baris_bank', 'lajur_pilot_owner', 'lajur_pilot_owner', 'UPDATE', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_a', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_b', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'DELETE', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'INSERT', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'MAINTAIN', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'REFERENCES', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRIGGER', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRUNCATE', False],
 ['relation', 'kas_bank_bukti_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'UPDATE', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_a', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_b', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_owner', 'lajur_pilot_owner', 'DELETE', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_owner', 'lajur_pilot_owner', 'INSERT', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_owner', 'lajur_pilot_owner', 'MAINTAIN', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_owner', 'lajur_pilot_owner', 'REFERENCES', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_owner', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRIGGER', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRUNCATE', False],
 ['relation', 'kas_bank_cocok', 'lajur_pilot_owner', 'lajur_pilot_owner', 'UPDATE', False],
 ['relation', 'kas_bank_nomor', 'lajur_pilot_owner', 'lajur_pilot_owner', 'DELETE', False],
 ['relation', 'kas_bank_nomor', 'lajur_pilot_owner', 'lajur_pilot_owner', 'INSERT', False],
 ['relation', 'kas_bank_nomor', 'lajur_pilot_owner', 'lajur_pilot_owner', 'MAINTAIN', False],
 ['relation', 'kas_bank_nomor', 'lajur_pilot_owner', 'lajur_pilot_owner', 'REFERENCES', False],
 ['relation', 'kas_bank_nomor', 'lajur_pilot_owner', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_nomor', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRIGGER', False],
 ['relation', 'kas_bank_nomor', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRUNCATE', False],
 ['relation', 'kas_bank_nomor', 'lajur_pilot_owner', 'lajur_pilot_owner', 'UPDATE', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_a', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_b', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'DELETE', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'INSERT', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'MAINTAIN', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'REFERENCES', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRIGGER', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRUNCATE', False],
 ['relation', 'kas_bank_peristiwa', 'lajur_pilot_owner', 'lajur_pilot_owner', 'UPDATE', False],
 ['relation', 'kas_bank_permintaan', 'lajur_pilot_owner', 'lajur_pilot_owner', 'DELETE', False],
 ['relation', 'kas_bank_permintaan', 'lajur_pilot_owner', 'lajur_pilot_owner', 'INSERT', False],
 ['relation', 'kas_bank_permintaan', 'lajur_pilot_owner', 'lajur_pilot_owner', 'MAINTAIN', False],
 ['relation', 'kas_bank_permintaan', 'lajur_pilot_owner', 'lajur_pilot_owner', 'REFERENCES', False],
 ['relation', 'kas_bank_permintaan', 'lajur_pilot_owner', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_permintaan', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRIGGER', False],
 ['relation', 'kas_bank_permintaan', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRUNCATE', False],
 ['relation', 'kas_bank_permintaan', 'lajur_pilot_owner', 'lajur_pilot_owner', 'UPDATE', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_a', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_b', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'DELETE', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'INSERT', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'MAINTAIN', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'REFERENCES', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'SELECT', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRIGGER', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'TRUNCATE', False],
 ['relation', 'kas_bank_revisi', 'lajur_pilot_owner', 'lajur_pilot_owner', 'UPDATE', False]]
PUBLIC_FUNCTIONS = frozenset({'kas_bank_batal7(p_key uuid, p_revisi integer, p jsonb)',
           'kas_bank_bukti_ubah7(p_key uuid, p_revisi integer, p jsonb)',
           'kas_bank_cocok7(p_key uuid, p_revisi integer, p jsonb)',
           'kas_bank_manual7(p_key uuid, p_revisi integer, p jsonb)'})
REGISTRY_FUNCTION = 'registri_rekonsiliasi_bank61()'
CONFIG_FIELDS = frozenset(('kind','status','operation','budget_seconds','rollback_min_reader',
    'module_after','modules_before','modules_after','tables_before','tables_after','checks_before',
    'checks_after','system_bindings_before','metadata_delta','sequence_names_before','sql_sha256',
    'core_sha256','backup4_sha256','dependency60_sha256','inherited69_sha256','reviewed_feature_sha',
    'schema_policy_sha256','main_sha256','core_catalog_before','core_catalog_after'))
_dependency = None


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None and value != '0'*64


def commit(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{40}',value) is not None and value != '0'*40


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def inherited():
    """Verify0060 before using its already-reviewed69/core dependency chain."""
    global _dependency
    path = pathlib.Path(__file__).with_name('pembelian60_maintenance.py')
    require(path.is_file() and not path.is_symlink(),'Unsafe frozen0060 dependency')
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DEPENDENCY60_SHA,'Frozen0060 dependency differs')
    if _dependency is None:
        namespace = {'__name__':'lajur_sealed60_dependency61','__file__':str(path)}
        exec(compile(raw,str(path),'exec'),namespace)
        _dependency = types.SimpleNamespace(**namespace)
    require(_dependency.CORE_SHA == CORE_SHA and _dependency.BACKUP4_SHA == BACKUP4_SHA
            and _dependency.INHERITED_SHA == INHERITED69_SHA and _dependency.SCOPE == SCOPE
            and _dependency.SEQUENCES == SEQUENCES and _dependency.MODULE == SOURCE_MODULE,
            'Frozen backup/source/target contract differs')
    _dependency.inherited()
    return _dependency


def load_core():
    return inherited().load_core()


def _checks(connection, checks, label):
    return inherited()._checks(connection,checks,label)


def _rows(value, width, label):
    require(type(value) in (list,tuple),label+' not reviewed')
    result = json.loads(json.dumps(value))
    require(all(type(row) is list and len(row) == width for row in result),label+' shape differs')
    return result


def _sorted_rows(rows):
    return sorted(rows,key=lambda row:json.dumps(row,sort_keys=True,separators=(',',':')))


def schema_policy():
    """Explicit allowlist, independent of observed metadata or a supplied golden."""
    require(type(NEW_TABLES) is frozenset and all(type(x) is str and re.fullmatch('[a-z_][a-z0-9_]*',x)
            for x in NEW_TABLES),'Final new table names are not reviewed')
    require(type(NEW_TABLE_STATES) is dict and set(NEW_TABLE_STATES) == NEW_TABLES,
            'Final initial table states are not reviewed')
    for name,state in NEW_TABLE_STATES.items():
        require(type(state) is dict and set(state) == {'count','sha256','order'}
                and type(state['count']) is int and state['count'] == 0
                and state['sha256'] == hashlib.sha256(b'').hexdigest() and state['order'] == 'PK',
                'Nonempty or unkeyed initialization needs a separate reviewed contract: '+name)
    require(type(REPLACED_FUNCTIONS) is frozenset and all(type(x) is str and '(' in x
            and x.endswith(')') for x in REPLACED_FUNCTIONS),'Final replaced functions are not reviewed')
    added = _rows(ADDED_DEFINITIONS,3,'Added definitions')
    keys = [(row[0],row[1]) for row in added]
    require(len(keys) == len(set(keys)),'Duplicate added metadata key')
    require(all(type(kind) is str and type(name) is str and type(attrs) is list
                and kind in ('table','column','constraint','index','trigger','policy','function','view')
                for kind,name,attrs in added),'Unsupported added metadata kind')
    by_key = {(row[0],row[1]):row[2] for row in added}
    for name in NEW_TABLES:
        require(('table',name) in by_key and by_key['table',name][:3] == ['lajur_pilot_owner',True,True],
                'New tenant table must keep owner and forced RLS: '+name)
    relations = {name for kind,name,_ in added if kind == 'table'}
    for name in relations-NEW_TABLES:
        require(('view',name) in by_key,'Unlisted physical table or unsupported relation: '+name)
    functions = {name:attrs for kind,name,attrs in added if kind == 'function'}
    for name,attrs in functions.items():
        require(len(attrs) == 4 and attrs[0] == 'lajur_pilot_owner'
                and type(attrs[1]) is bool and type(attrs[2]) is list
                and 'search_path=pg_catalog' in attrs[2]
                and all(type(value) is str and (value == 'search_path=pg_catalog' or value.startswith('lajur.')) for value in attrs[2]),
                'New function owner or search path differs: '+name)
    require(type(REGISTRY_FUNCTION) is str and REGISTRY_FUNCTION in functions,
            'Final registry function is not reviewed')
    require(type(PUBLIC_FUNCTIONS) is frozenset and PUBLIC_FUNCTIONS <= set(functions),
            'Final public function allowlist is not reviewed')
    acl = _rows(ADDED_ACL,6,'Added ACL')
    require(len(acl) == len({tuple(row) for row in acl}),'Duplicate added ACL row')
    owner_relation = {'SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER','MAINTAIN'}
    for kind,name,grantee,grantor,privilege,grantable in acl:
        require(grantor == 'lajur_pilot_owner' and grantable is False
                and grantee in ('lajur_pilot_owner','lajur_pilot_a','lajur_pilot_b',
                                'lajur_pilot_identity','lajur_automation_executor'),
                'Public, foreign or grant-option privilege is unsupported')
        require((kind == 'relation' and name in relations) or (kind == 'function' and name in functions),
                'ACL may not change an existing or unreviewed object')
        if grantee == 'lajur_pilot_owner':
            require((kind == 'relation' and privilege in owner_relation)
                    or (kind == 'function' and privilege == 'EXECUTE'),'Unsupported owner privilege')
        elif grantee in ('lajur_pilot_a','lajur_pilot_b'):
            require((kind == 'relation' and privilege == 'SELECT')
                    or (kind == 'function' and privilege == 'EXECUTE'
                        and name in PUBLIC_FUNCTIONS|{REGISTRY_FUNCTION}),
                    'Application DML or private helper execution is unsupported')
        else:
            require(kind == 'function' and name == REGISTRY_FUNCTION and privilege == 'EXECUTE',
                    'Identity/System may receive only the metadata registry capability')
    return dict(new_tables=sorted(NEW_TABLES),new_table_states=NEW_TABLE_STATES,
        replaced_functions=sorted(REPLACED_FUNCTIONS),added_definitions=_sorted_rows(added),
        added_acl=_sorted_rows(acl),public_functions=sorted(PUBLIC_FUNCTIONS),registry_function=REGISTRY_FUNCTION)


def policy_pinned():
    try:
        return digest(SCHEMA_POLICY_SHA) and canonical_sha(schema_policy()) == SCHEMA_POLICY_SHA
    except (RuntimeError,TypeError,ValueError,KeyError):
        return False


def pinned():
    return (type(MODULE) is list and len(MODULE) == 2 and type(MODULE[0]) is str
        and re.fullmatch('0061_[a-z0-9_]+',MODULE[0]) is not None
        and type(CONTRACT_MODULE) is str and re.fullmatch(r'app\.[a-z_][a-z0-9_]*',CONTRACT_MODULE) is not None
        and commit(REVIEWED_FEATURE_SHA) and all(digest(value) for value in
            (MODULE[1],SOURCE_MODULE[1],CATALOG61,SYSTEM_AFTER61,SQL_RENDER_SHA,CORE_AFTER61))
        and CORE_AFTER61 != SOURCE_CORE_CATALOG and policy_pinned())


def target_table_count():
    return SOURCE_TABLE_COUNT + len(schema_policy()['new_tables'])


def registry_contract(before, after):
    require(type(before) is list and type(after) is list and len(before) == SOURCE_REGISTRY_COUNT
            and len(after) == SOURCE_REGISTRY_COUNT+1,'Require exact source60 and successor61')
    require(all(type(row) is list and len(row) == 2 and type(row[0]) is str and digest(row[1])
                for row in before+after),'Invalid module row')
    require([int(row[0][:4]) for row in before] == list(range(4,61)) and before[-1] == SOURCE_MODULE,
            'Unexpected source60 registry')
    require(after[:-1] == before and after[-1] == MODULE,'Existing module or successor61 registry changed')
    return 60


def _narrow_delta(delta):
    policy = schema_policy()
    removed = _rows(delta['definitions']['removed'],3,'Removed definitions')
    require(all(row[0] == 'function' for row in removed)
            and {row[1] for row in removed} == REPLACED_FUNCTIONS and len(removed) == len(REPLACED_FUNCTIONS),
            'Only explicitly reviewed function bodies may be replaced')
    added = _rows(delta['definitions']['added'],3,'Observed added definitions')
    replacements = [row for row in added if row[0] == 'function' and row[1] in REPLACED_FUNCTIONS]
    require(len(replacements) == len(REPLACED_FUNCTIONS),'Replacement function missing or duplicated')
    old = {row[1]:row[2] for row in removed}
    for _,name,attrs in replacements:
        require(type(attrs) is list and len(attrs) == 4 and type(old[name]) is list
                and len(old[name]) == 4 and old[name][:-1] == attrs[:-1],
                'Existing function owner/security settings changed: '+name)
    remaining = [row for row in added if not(row[0] == 'function' and row[1] in REPLACED_FUNCTIONS)]
    require(_sorted_rows(remaining) == policy['added_definitions'],'Unreviewed new metadata definition')
    require(delta['acl']['removed'] == [],'Existing privileges changed')
    require(_sorted_rows(_rows(delta['acl']['added'],6,'Observed ACL')) == policy['added_acl'],
            'Unreviewed privilege addition')


def transition(before, after, expected_delta=None, *, allow_golden=False):
    policy = schema_policy()
    require(len(before['tables']) == SOURCE_TABLE_COUNT
            and set(after['tables']) == set(before['tables'])|NEW_TABLES
            and not set(before['tables'])&NEW_TABLES,'Unexpected source or successor table membership')
    require(before['tables']['migrasi_modul']['count'] == SOURCE_REGISTRY_COUNT
            and after['tables']['migrasi_modul']['count'] == SOURCE_REGISTRY_COUNT+1,'Unexpected registry count')
    for name,value in before['tables'].items():
        if name != 'migrasi_modul':
            require(after['tables'][name] == value,'Existing rows changed: '+name)
    for name in policy['new_tables']:
        require(after['tables'][name] == NEW_TABLE_STATES[name],'Unexpected initial new-table contents: '+name)
    require(set(before['sequences']) == SEQUENCES and before['sequences'] == after['sequences'],
            'All four sequence identities/values must be preserved')
    for key in ('database_locale','data_hash_algorithm'):
        require(before[key] == after[key],'Locale/hash contract changed')
    delta = {key:{'removed':[row for row in before[key] if row not in after[key]],
                  'added':[row for row in after[key] if row not in before[key]]} for key in ('definitions','acl')}
    delta = json.loads(json.dumps(delta));_narrow_delta(delta)
    if expected_delta is None:
        require(allow_golden,'Reviewed metadata delta required')
    else:
        require(delta == json.loads(json.dumps(expected_delta)),'Unexpected metadata transition')
    return delta


def callback(core, config, sql_bytes):
    def install(connection, before, out, deadline):
        bindings = core.system_bindings41(connection);security = core.system_security41(connection)
        core.record(out/'migration-intent.json',dict(operation=config['operation'],module=MODULE,
            sql_sha256=config['sql_sha256'],reviewed_feature_sha=REVIEWED_FEATURE_SHA,
            schema_policy_sha256=SCHEMA_POLICY_SHA,backup4_sha256=BACKUP4_SHA))
        env = {'PATH':'/usr/bin:/bin','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off','LC_ALL':'C.UTF-8'}
        with (out/'migration-stdout.private').open('xb') as stream:
            os.chmod(stream.name,0o600)
            core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1',
                '-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,
                'migration60to61',deadline,data=sql_bytes,stdout=stream,env=env)
        require([list(row) for row in connection.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]
                == config['modules_after'],'Successor registry differs')
        _checks(connection,config['checks_after'],'Reader61 readiness')
        require(core.system_bindings41(connection) == bindings and core.system_security41(connection) == security,
                'System bindings/security changed')
        after = core.read_snapshot(connection,deadline)
        delta = transition(before,after,config.get('metadata_delta'),allow_golden=config['kind']=='fixture')
        core.record(out/'metadata-transition61.json',delta);core.record(out/'snapshot-after.json',after)
        proof = dict(status='PASS_SCHEMA61',operation=config['operation'],tables_before=SOURCE_TABLE_COUNT,
            tables_after=target_table_count(),sequences_retained=4,old_rows_unchanged=True,
            system_bindings_unchanged=True,reader61_ready=True,rollback_min_reader=MODULE[0])
        core.record(out/'migration-verified.json',proof)
        return proof
    return install


def validate_config(config, sql_bytes):
    require(pinned(),'Final reviewed0061 source, schema policy and renderer pins required')
    require(type(config) is dict and config.get('kind') in ('fixture','beta'),'Explicit fixture/Beta kind required')
    extra = {'fixture_attestation'} if config['kind'] == 'fixture' else {
        'target','reader61_workers0_drained','reader61_flag0_on60_verified','operator61_rehearsal_pass'}
    require(set(config) == CONFIG_FIELDS|extra,'Missing or unknown operator configuration field')
    require(type(config['operation']) is str and re.fullmatch('[0-9a-f]{32}',config['operation']) is not None,
            'Exact operation identity required')
    require(digest(config['main_sha256']),'Exact adapter source identity required')
    for key in ('checks_before','checks_after'):
        require(type(config[key]) is list and config[key] and all(type(row) is list and len(row) == 3
                and type(row[0]) is str and type(row[2]) is str for row in config[key]),
                'Sealed readiness checks are missing or malformed')
    source = registry_contract(config['modules_before'],config['modules_after'])
    require(config.get('module_after') == MODULE and config.get('core_sha256') == CORE_SHA
        and config.get('backup4_sha256') == BACKUP4_SHA and config.get('dependency60_sha256') == DEPENDENCY60_SHA
        and config.get('inherited69_sha256') == INHERITED69_SHA and config.get('reviewed_feature_sha') == REVIEWED_FEATURE_SHA
        and config.get('schema_policy_sha256') == SCHEMA_POLICY_SHA
        and config.get('core_catalog_before') == SOURCE_CORE_CATALOG
        and config.get('core_catalog_after') == CORE_AFTER61,'Frozen source or policy identity differs')
    require(config.get('sql_sha256') == SQL_RENDER_SHA and hashlib.sha256(sql_bytes).hexdigest() == SQL_RENDER_SHA,
            'Official rendered SQL differs')
    require(config.get('budget_seconds') == 90 and config.get('rollback_min_reader') == MODULE[0]
            and config.get('tables_before') == SOURCE_TABLE_COUNT and config.get('tables_after') == target_table_count(),
            'Unreviewed budget, footprint or rollback reader')
    names = config.get('sequence_names_before')
    require(type(names) is list and len(names) == 4 and set(names) == SEQUENCES,'Exact four sequences required')
    if config['kind'] == 'fixture':
        require(os.environ.get('LAJUR_REKONSILIASI61_OPERATOR_FIXTURE') == 'SYNTHETIC_CORE_ONLY'
                and not any(key.startswith('RAILWAY_') for key in os.environ),'Isolated synthetic operator only')
        att = config.get('fixture_attestation',{})
        require(att.get('status') == 'ATTESTED_OWNED_SYNTHETIC_CONTAINER' and att.get('owner') == 'root'
            and att.get('network_mode') == 'none' and re.fullmatch('[0-9a-f]{64}',att.get('container_id','')) is not None
            and att.get('image_id') == 'sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8',
            'Root-attested isolated fixture identity required')
    else:
        require(config.get('status') == 'SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta bundle not sealed')
        target = config.get('target',{})
        require(type(target) is dict and set(target) == set(SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}
            and type(target['RAILWAY_DEPLOYMENT_ID']) is str and re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',target['RAILWAY_DEPLOYMENT_ID']) is not None
            and all(target[key] == value for key,value in SCOPE.items())
            and all(os.environ.get(key) == value for key,value in target.items()),'Exact Beta target/deployment differs')
        require(config.get('reader61_workers0_drained') is True and config.get('reader61_flag0_on60_verified') is True
                and config.get('operator61_rehearsal_pass') is True,'Reader/drain/rehearsal evidence missing')
        require(digest(METADATA_60_SHA) and config.get('metadata_delta') is not None
                and canonical_sha(config['metadata_delta']) == METADATA_60_SHA,'Reviewed60 metadata golden required')
    return source


def _shared_namespace(core, config):
    """Require preparation before the frozen engine can claim a maintenance lease."""
    path = core.GLOBAL_OWNER.parent;require(path == pathlib.Path('/var/lib/postgresql/lajur-maintenance'),
                                         'Frozen maintenance namespace differs')
    require(path.is_dir() and not path.is_symlink() and (path.stat().st_uid,path.stat().st_gid) == (999,999)
            and path.stat().st_mode&0o777 == 0o700,'Maintenance namespace not privately prepared')
    marker = path/'scope.json'
    require(marker.is_file() and not marker.is_symlink() and (marker.stat().st_uid,marker.stat().st_gid) == (999,999)
            and marker.stat().st_mode&0o777 == 0o600 and marker.stat().st_nlink == 1,'Maintenance scope marker differs')
    scope = json.loads(marker.read_text())
    require(scope.get('purpose') == 'LAJUR_INTERNAL_MAINTENANCE' and scope.get('version') == 1,
            'Maintenance scope purpose differs')
    if config['kind'] == 'beta':
        require(scope.get('target') == SCOPE,'Maintenance namespace belongs to another target')
    else:
        target = scope.get('target',{});att = config['fixture_attestation']
        require(target.get('kind') == 'fixture' and target.get('owner') == 'root'
                and target.get('container_id') == att['container_id'],'Maintenance namespace belongs to another fixture')


def run(config, sql_bytes):
    source = validate_config(config,sql_bytes)
    require((os.getuid(),os.getgid()) == (999,999) and os.path.ismount('/var/lib/postgresql'),
            'Mounted PostgreSQL identity required')
    core,operation = load_core();_shared_namespace(core,config)
    def preflight(connection):
        core.physical(connection)
        require(core.system_bindings41(connection) == config['system_bindings_before'],'System bindings differ')
        core.system_security41(connection)
        require(connection.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone() == (0,),
                'Prepared transaction requires review')
        names = [row[0] for row in connection.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename")]
        require(names == sorted(config['sequence_names_before']),'Unexpected sequence membership')
        _checks(connection,config['checks_before'],'Source'+str(source)+' readiness')
    return operation(CODE.parent/'runs'/config['operation'],config['operation'],config['modules_before'],
        callback(core,config,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+config['operation'][:16],
        preflight=preflight,expected_tables=SOURCE_TABLE_COUNT)


def private_file(name, expected):
    require(digest(expected) and pathlib.Path(name).name == name,'Invalid sealed source identity')
    path = CODE/name
    require(path.is_file() and not path.is_symlink() and path.stat().st_uid == os.getuid()
            and not path.stat().st_mode&0o077,'Unsafe sealed file')
    raw = path.read_bytes();require(hashlib.sha256(raw).hexdigest() == expected,'Sealed source differs')
    return raw


def main():
    for path in (CODE.parent,CODE):
        require(path.is_dir() and not path.is_symlink() and path.stat().st_uid == os.getuid()
                and not path.stat().st_mode&0o077,'Private operator namespace differs')
    require(len(sys.argv) == 3 and pathlib.Path(sys.argv[1]) == CODE/'config.json','Expected sealed configuration')
    config = json.loads(private_file('config.json',sys.argv[2]))
    for name,pin in (('maintenance_core.py',CORE_SHA),('biaya69_maintenance.py',INHERITED69_SHA),
                     ('pembelian60_maintenance.py',DEPENDENCY60_SHA),('rekonsiliasi61_maintenance.py',config['main_sha256'])):
        private_file(name,pin)
    sql_bytes = private_file('migration0061.sql',config['sql_sha256'])
    def interrupted(signum,frame):
        raise RuntimeError('Reconciliation61 operator interrupted')
    for event in (signal.SIGHUP,signal.SIGTERM,signal.SIGINT):
        signal.signal(event,interrupted)
    result = run(config,sql_bytes)
    print(json.dumps(dict(status=result['status'],phase=result['phase'],operation=config['operation'],
        backup=result['backup']['status'],migration=result['callback']['status'],cleanup=result['cleanup']['status'])))


if __name__ == '__main__':
    main()
