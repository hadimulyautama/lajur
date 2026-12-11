"""DRAFT: root-reviewed, metadata-only historical activation on owned fixture74.

Do not run this file merely because it exists. Root reviews its SHA and supplies
ASSET74-HISTORY-SOURCE.json, then executes the copied file INSIDE the exact
isolated container. This file never invokes Docker, a worker, a financial writer,
GRANT, a clock override, or INSERT into journals/depreciation entries. Source65
must already have been created and recognized through the public application.

Precedent (reference only, NEVER replay its old target):
  lajur-kas-bank61-runtime/qa-aset62/metadata_seed63_draft.py
  SHA256 83bbf679d3b0a0fefad315e960fba6457f8ce5d94978bd81a5641a3d564ed65b
  metadata63-v5-c9ea2351c6db/INDEPENDENT-METADATA-SEED-CLOSEOUT.json

Manifest contract (all IDs/receipts come from actual new fixture evidence):
  kind: ROOT_APPROVED_METADATA65_HISTORY74_SEED_ONLY; root_reviewed: true
  harness_sha256; operation; container; database: postgres; database_oid
  runtime_source: absolute directory containing sealed app/ package
  source_pins: {app/<file>.py: sha256}; registry_sha256; catalogue_sha256
  binding_body_sha256; table_count; sequence_count; database_timezone
  source_fixture_manifest: path; source_fixture_manifest_sha256
  receipts: [{path, sha256, expected_status}] -- at least source65, runtime stop,
    and final DP/catalogue seal. Each receipt must name exact operation/container.
  background_workers_off: true; runtime_stopped: true
  unresolved_operations_closed: true; allow_dispatch: false
  company_id: tenant B UUID; human_role: lajur_pilot_b
  principals: {a: {company_id, role, role_oid}, b: {company_id, role, role_oid}}
  expected_due_before: {a: [selector JSON...], b: [selector JSON...]}
  assets: exactly two entries, variant normal / race, each with
    document_id, version_id, revision, unit_id, asset_id, acquisition_id,
    recognition_event_id (parent65), recognition_child_id (actual journal62),
    plan_id (new), activation_key (new).
  accounts: {ASSET: '1700', ACCUM: '1790', EXPENSE: '6100'}
  output: new absolute directory below /var/lib/postgresql/return74-bootstrap/

Fixed oracle: each recognized unit Rp100m = 10000000000 minor, no PPN,
recognition/ready 2026-10-01; modeled activation 2026-10-01 12:00 WIB;
manual start 2026-10-02; 96 months; residual Rp4m = 400000000 minor.
First dates Oct20/Nov20 must be due, Dec20 not due at actual server date.
The original acquisition creation/posting timestamps remain REAL and untouched.
Baseline may contain journals, other assets, schedules and completed QA facts.
Only five metadata tables may change: 12 rows total, no sequence changes.

This models historical fixture metadata, NOT historical UI activation and NOT
approval of retrospective activation/catch-up on hosted business data. Review
the source65 join and exact current startup gate before setting root_reviewed.
Fork/select the normal/race variants BEFORE any worker consumes both due dates.
"""

from pathlib import Path
from uuid import UUID
from datetime import date, datetime
import hashlib
import json
import os
import re
import sys


OPERATION = '4c87ef4b3ef544e4807b7b46c6d89a41'
CONTAINER = '54a572a8d42c55ad9a128d6e4bfb8b6b6e6bda77508791822f4e30fb53b64703'
FIXTURE_HOST = 'lajur-fixture68.railway.internal'
AUTH = Path('/var/lib/postgresql/return74-bootstrap/auth.private.json')
CA = '/tmp/lajur-native68/public-ca.pem'
BASIS = 10000000000
RESIDUAL = 400000000
START = date(2026, 10, 2)
MODELED = datetime.fromisoformat('2026-10-01T12:00:00+07:00')
DELTA = {'request_aset_kandidat': 4, 'rencana_susut_aset_kandidat': 2,
         'audit_rencana_susut_kandidat': 2, 'review_susut_posting_kandidat': 2,
         'jadwal_susut63': 2}
REQUIRED_PINS = {'app/financial_startup74.py', 'app/aset_susut62_runner.py',
                 'app/aset_gate62.py', 'app/jadwal_runner.py',
                 'app/pengadaan_startup67.py'}

# Observer query only: connect unit65 -> parent recognition65 -> actual child62
# -> canonical acquisition journal, and require the exact latest approved source.
# It does not invoke a private business function or manufacture an acquisition.
SOURCE_SQL = """SELECT to_jsonb(u),to_jsonb(p),to_jsonb(e),to_jsonb(child),
 to_jsonb(a),to_jsonb(pf),to_jsonb(v),to_jsonb(received),to_jsonb(j)
 FROM lajur.identitas_unit_pembelian65 u
 JOIN lajur.pengakuan_unit_pembelian65 p
 ON(p.perusahaan_id,p.dokumen_id,p.unit_id)=(u.perusahaan_id,u.dokumen_id,u.unit_id)
 JOIN lajur.peristiwa_pembelian_aset65 e
 ON(e.perusahaan_id,e.dokumen_id,e.id,e.jenis)=(p.perusahaan_id,p.dokumen_id,p.peristiwa_id,'akui')
 JOIN lajur.event_nonstok_kandidat child
 ON(child.perusahaan_id,child.id,child.perolehan_id,child.jenis)
 =(p.perusahaan_id,p.pengakuan_anak,u.perolehan_id,'akui')
 JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(u.perusahaan_id,u.aset_id)
 JOIN LATERAL(SELECT x.* FROM lajur.profil_akun_aset62 x
  WHERE(x.perusahaan_id,x.aset_id)=(a.perusahaan_id,a.id)ORDER BY revisi DESC LIMIT 1)pf ON true
 JOIN LATERAL(SELECT x.* FROM lajur.versi_dokumen_pembelian65 x
  WHERE(x.perusahaan_id,x.dokumen_id)=(u.perusahaan_id,u.dokumen_id)ORDER BY revisi DESC LIMIT 1)v
 ON v.status='disetujui'
 JOIN lajur.unit_penerimaan_pembelian65 received
 ON(received.perusahaan_id,received.dokumen_id,received.revisi,received.id)
 =(u.perusahaan_id,u.dokumen_id,u.revisi_penerimaan,u.unit_id)
 JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(child.perusahaan_id,child.jurnal_id)
 WHERE(u.perusahaan_id,u.dokumen_id,u.unit_id)=(%s,%s,%s)
 AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv
  WHERE(inv.perusahaan_id,inv.asal_id)=(child.perusahaan_id,child.id))
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 inv
  WHERE(inv.perusahaan_id,inv.asal_id)=(e.perusahaan_id,e.id))"""

# Same eight components as binding_susut_posting_kandidat. Its exact native body
# is pinned below; public snapshot equality after commit is a separate gate.
BINDING_SQL = """SELECT jsonb_build_object(
 'plan',to_jsonb(p),'aset',jsonb_build_object('mode',a.mode,'tanggal_tiba',a.tanggal_tiba,'tanggal_siap',a.tanggal_siap),
 'sumber',to_jsonb(s),'bukti',jsonb_build_object('bukti',to_jsonb(b),'audit',to_jsonb(ba)),
 'profil',jsonb_build_object('perusahaan_id',pf.perusahaan_id,'akun_beban',pf.akun_beban,
  'akun_akumulasi',pf.akun_akumulasi,'scope','garis_lurus_bulan_penuh','referensi',pf.referensi),
 'profil_revisi',pf.revisi,'aktivasi_manual',to_jsonb(aa),
 'jurnal_pengakuan',jsonb_build_object('header',to_jsonb(j),'baris',
  (SELECT jsonb_agg(to_jsonb(z)ORDER BY z.urutan)FROM lajur.baris_jurnal z
   WHERE(z.perusahaan_id,z.jurnal_id)=(s.perusahaan_id,s.jurnal_id))))
 FROM lajur.rencana_susut_aset_kandidat p
 JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(p.perusahaan_id,p.aset_id)
 JOIN lajur.event_nonstok_kandidat s ON(s.perusahaan_id,s.id)=(p.perusahaan_id,p.pengakuan_id)
 JOIN LATERAL(SELECT x.*FROM lajur.profil_akun_aset62 x
  WHERE(x.perusahaan_id,x.aset_id)=(p.perusahaan_id,p.aset_id)ORDER BY revisi DESC LIMIT 1)pf ON true
 JOIN lajur.bukti_penerimaan_aset_kandidat b ON(b.perusahaan_id,b.id)=(s.perusahaan_id,s.penerimaan_id)
 JOIN LATERAL(SELECT x.*FROM lajur.audit_penerimaan_aset_kandidat x
  WHERE(x.perusahaan_id,x.bukti_id)=(b.perusahaan_id,b.id)ORDER BY revisi DESC LIMIT 1)ba
 ON ba.id=s.penerimaan_audit_id
 JOIN lajur.audit_rencana_susut_kandidat aa
 ON(aa.perusahaan_id,aa.aset_id,aa.aksi)=(p.perusahaan_id,p.aset_id,'mulai')
 JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(s.perusahaan_id,s.jurnal_id)
 WHERE(p.perusahaan_id,p.aset_id)=(%s,%s)AND s.jenis='akui'AND ba.status='diterima'
 AND ba.payload->'data'->>'penguasaan'='terverifikasi'AND a.mode='dengan'
 AND a.tanggal_siap=p.tanggal_siap
 AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat inv
 WHERE(inv.perusahaan_id,inv.asal_id)=(s.perusahaan_id,s.id))"""


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value)


def write(path, value):
    path = Path(path)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2, default=str) + '\n')
    temporary.chmod(0o600)
    os.replace(temporary, path)


def identities(company, asset, row):
    child = lambda part: UUID(hashlib.md5(
        f'aset63/activation/{part}/{company}/{asset}'.encode()).hexdigest())
    result = {'plan': UUID(row['plan_id']), 'key': UUID(row['activation_key']),
              'review_key': child('request'), 'review': child('review'), 'job': child('job')}
    assert len(set(result.values())) == 5
    return result


def main(manifest_path):
    h = json.loads(Path(manifest_path).read_text())
    assert h['root_reviewed'] is True and h['kind'] == 'ROOT_APPROVED_METADATA65_HISTORY74_SEED_ONLY'
    assert h['harness_sha256'] == sha(__file__)
    assert os.environ.get('SYNTHETIC_CORE_ONLY') == '1'
    assert not any(name.startswith('RAILWAY_') for name in os.environ)
    assert (h['operation'], h['container'], h['database']) == (OPERATION, CONTAINER, 'postgres')
    assert h['human_role'] == 'lajur_pilot_b'
    assert h['background_workers_off'] is True and h['runtime_stopped'] is True
    assert h['unresolved_operations_closed'] is True and h['allow_dispatch'] is False
    assert h['accounts'] == {'ASSET': '1700', 'ACCUM': '1790', 'EXPENSE': '6100'}
    assert type(h['database_oid']) is int and h['database_oid'] > 0
    assert Path(manifest_path).name == 'ASSET74-HISTORY-SOURCE.json'
    assert sha(h['source_fixture_manifest']) == h['source_fixture_manifest_sha256']
    fixture = json.loads(Path(h['source_fixture_manifest']).read_text())
    assert (fixture['container'], fixture['operation'], fixture['network']) == (CONTAINER, OPERATION, 'none')
    assert fixture['status'] == 'ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION' and not fixture.get('removed')
    assert len(h['receipts']) >= 3
    for ref in h['receipts']:
        assert digest(ref['sha256']) and sha(ref['path']) == ref['sha256']
        proof = json.loads(Path(ref['path']).read_text())
        assert proof['status'] == ref['expected_status']
        assert (proof['operation'], proof['container']) == (OPERATION, CONTAINER)
    assets = h['assets']
    assert len(assets) == 2 and {x['variant'] for x in assets} == {'normal', 'race'}
    assert len({x['asset_id'] for x in assets}) == len({x['unit_id'] for x in assets}) == 2
    assert len({x['acquisition_id'] for x in assets}) == len({x['recognition_child_id'] for x in assets}) == 2
    company = UUID(h['company_id'])
    assert str(company) == h['principals']['b']['company_id']
    assert h['principals']['a']['company_id'] != str(company)
    assert set(h['principals']) == set(h['expected_due_before']) == {'a', 'b'}
    root = Path(h['runtime_source']).resolve()
    assert root.is_absolute() and root.is_relative_to('/var/lib/postgresql')
    assert REQUIRED_PINS <= set(h['source_pins'])
    for name, pin in h['source_pins'].items():
        p = (root / name).resolve()
        assert p.is_relative_to(root) and digest(pin) and sha(p) == pin
    sys.path[:0] = ['/tmp/qa-deps', str(root)]
    import psycopg
    from psycopg import sql
    from psycopg.types.json import Jsonb
    from app import financial_startup74 as gate
    assert gate.pinned() and gate.MIGRATION_SHA == h['registry_sha256'] and gate.EXPECTED == h['catalogue_sha256']
    assert digest(h['binding_body_sha256'])
    auth = json.loads(AUTH.read_text())

    def admin():
        return psycopg.connect(host='/var/run/postgresql', dbname='postgres', user='postgres', connect_timeout=3)

    def principal(role):
        return psycopg.connect(host=FIXTURE_HOST, hostaddr='127.0.0.1', dbname='postgres',
            user=role, password=auth['db_passwords'][role], sslmode='verify-full',
            sslrootcert=CA, connect_timeout=3)

    def snapshot(c):
        names = c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename").fetchall()
        assert len(names) == h['table_count']
        tables = {}
        for name, in names:
            count, checksum = c.execute(sql.SQL("SELECT count(*),encode(sha256(convert_to(coalesce("
                "string_agg(encode(sha256(convert_to(to_jsonb(x)::text,'UTF8')),'hex'),''ORDER BY "
                "encode(sha256(convert_to(to_jsonb(x)::text,'UTF8')),'hex')),''),'UTF8')),'hex')"
                "FROM lajur.{} x").format(sql.Identifier(name))).fetchone()
            tables[name] = {'count': count, 'sha256': checksum}
        seqs = c.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall()
        assert len(seqs) == h['sequence_count']
        return {'tables': tables, 'sequences': {name: list(c.execute(sql.SQL(
            'SELECT last_value,is_called FROM lajur.{}').format(sql.Identifier(name))).fetchone()) for name, in seqs}}

    def queues():
        result = {}
        for name, p in h['principals'].items():
            assert p['role'] == 'lajur_sistem_' + p['company_id'].replace('-', '')
            with principal(p['role']) as c:
                c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                assert c.pgconn.ssl_in_use
                assert c.execute('SELECT session_user,current_user,(SELECT oid::bigint FROM pg_roles WHERE rolname=session_user)').fetchone() == (p['role'], p['role'], p['role_oid'])
                result[name] = [r[0] for r in c.execute('SELECT *FROM lajur.aset_susut_jatuh_tempo62(%s,%s)', (10, []))]
                assert c.execute('SELECT pg_current_xact_id_if_assigned()').fetchone() == (None,)
        return result

    out = Path(h['output'])
    assert out.is_absolute() and out.is_relative_to('/var/lib/postgresql/return74-bootstrap')
    assert not out.exists(), 'Existing seed receipt: reconcile, never retry'
    out.mkdir(mode=0o700)
    report = {'status': 'PREFLIGHT_METADATA65_HISTORY74', 'operation': OPERATION,
        'container': CONTAINER, 'manifest_sha256': sha(manifest_path), 'financial_calls': False,
        'worker_dispatch': False, 'commit_attempted': False, 'full_ci': False, 'beta_touched': False,
        'provenance': 'MODELED_SYNTHETIC_METADATA_NOT_HISTORICAL_UI_NOT_LIVE_BACKFILL'}
    write(out / 'report.json', report)
    try:
        with principal(h['human_role']) as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            assert c.pgconn.ssl_in_use and gate.ready(c)
            actor, tenant = c.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
            assert tenant == company and c.execute("SELECT current_setting('TimeZone')").fetchone() == (h['database_timezone'],)
            dates = [c.execute('SELECT lajur.tanggal_susut63(%s,%s)', (START, n)).fetchone()[0] for n in (1, 2, 3)]
            today = c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
            assert dates == [date(2026, 10, 20), date(2026, 11, 20), date(2026, 12, 20)]
            assert dates[1] <= today < dates[2]
            for day in (date(2026, 10, 1), START, *dates[:2]):
                assert c.execute('SELECT lajur.periode_jurnal_manual35(%s)', (day,)).fetchone() == (True,)
        before_queues = queues()
        assert before_queues == h['expected_due_before']
        prepared = []
        for row in assets:
            asset = UUID(row['asset_id'])
            ids = identities(company, asset, row)
            prepared.append((row, asset, ids))
        all_ids = [value for _, _, ids in prepared for value in ids.values()]
        assert len(set(all_ids)) == 10
        bindings = {}
        with admin() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
            c.execute("SET LOCAL statement_timeout='20s'")
            c.execute("SET LOCAL lock_timeout='3s'")
            assert c.execute('SELECT current_database(),session_user,current_user,(SELECT oid::bigint FROM pg_database WHERE datname=current_database())').fetchone() == ('postgres', 'postgres', 'postgres', h['database_oid'])
            assert c.execute("SELECT current_setting('TimeZone')").fetchone() == (h['database_timezone'],)
            assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND pid<>pg_backend_pid()AND backend_type='client backend'").fetchone() == (0,)
            c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)')
            assert c.execute('SELECT lajur.registri_inti_keuangan74()').fetchone() == (h['registry_sha256'],)
            assert c.execute("SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid='lajur.binding_susut_posting_kandidat(uuid)'::regprocedure").fetchone() == (h['binding_body_sha256'],)
            columns = c.execute("SELECT r.relname,a.attname FROM pg_attribute a JOIN pg_class r ON r.oid=a.attrelid JOIN pg_namespace n ON n.oid=r.relnamespace WHERE n.nspname='lajur'AND r.relkind='r'AND a.attnum>0 AND NOT a.attisdropped AND a.atttypid='uuid'::regtype ORDER BY r.relname,a.attnum").fetchall()
            for table, col in columns:
                assert c.execute(sql.SQL('SELECT count(*)FROM lajur.{} WHERE {}=ANY(%s)').format(sql.Identifier(table), sql.Identifier(col)), (all_ids,)).fetchone() == (0,)
            before = snapshot(c)
            write(out / 'before.json', before)
            for row, asset, ids in prepared:
                found = c.execute(SOURCE_SQL, (company, UUID(row['document_id']), UUID(row['unit_id']))).fetchall()
                assert len(found) == 1
                unit, recognition, parent, child, register, profile, version, received, journal = found[0]
                assert (unit['aset_id'], unit['perolehan_id'], recognition['pengakuan_anak'], parent['id']) == (str(asset), row['acquisition_id'], row['recognition_child_id'], row['recognition_event_id'])
                assert (version['id'], version['revisi']) == (row['version_id'], row['revision'])
                assert recognition['basis'] == child['jumlah'] == BASIS
                assert child['tanggal'] == parent['tanggal'] == register['tanggal_siap'] == '2026-10-01'
                assert register['mode'] == 'dengan' and register['tanggal_tiba'] <= register['tanggal_siap']
                assert (profile['akun_aset'], profile['akun_beban'], profile['akun_akumulasi']) == ('1700', '6100', '1790')
                tax = child['snapshot'].get('ppn_unit') or {}
                assert isinstance(tax, dict) and int(tax.get('ppn', 0)) == 0
                assert (received['versi_dokumen'], received['revisi_dokumen']) == (row['version_id'], row['revision'])
                assert journal['id'] == child['id'] == row['recognition_child_id'] and journal['tanggal'] == '2026-10-01'
                assert (journal['permintaan_id'], journal['diposting_oleh'], journal['draf_id'], journal['revisi_draf']) == (child['permintaan_id'], child['pengguna_id'], child['id'], 1)
                assert (child['snapshot']['debit'], child['snapshot']['kredit']) == ('1700', '2100')
                ledger = c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE perusahaan_id=%s AND jurnal_id=%s ORDER BY akun', (company, UUID(child['jurnal_id']))).fetchall()
                assert ledger == [('1700', BASIS, 0), ('2100', 0, BASIS)]
                assert c.execute('SELECT count(*)FROM lajur.audit_posting WHERE perusahaan_id=%s AND jurnal_id=%s AND pengguna_id=%s', (company, UUID(child['jurnal_id']), UUID(child['pengguna_id']))).fetchone() == (1,)
                for table in ('rencana_susut_aset_kandidat', 'audit_rencana_susut_kandidat', 'review_susut_posting_kandidat', 'entry_susut_kandidat', 'koreksi_susut_kandidat', 'jadwal_susut63', 'pelaksanaan_susut63'):
                    assert c.execute(sql.SQL('SELECT count(*)FROM lajur.{} WHERE perusahaan_id=%s AND aset_id=%s').format(sql.Identifier(table)), (company, asset)).fetchone() == (0,)
                data = dict(pengakuan_id=row['recognition_child_id'], mulai=START.isoformat(), metode='garis_lurus', umur_bulan='96', residu=str(RESIDUAL), prorata='bulan_penuh', kebijakan='buku_eksplisit', alasan='QA74 modeled historical activation metadata only; not historical UI or live backfill')
                payload = dict(aset=str(asset), aksi='mulai', data=data)
                c.execute('INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id,waktu)VALUES(%s,%s,%s,%s,%s,%s,%s)', (company, ids['key'], actor, 'penyusutan', Jsonb(payload), ids['plan'], MODELED))
                c.execute('INSERT INTO lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id,id,pengakuan_id,perolehan_id,basis,tanggal_pengakuan,tanggal_siap,tanggal_mulai,konfigurasi)VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)', (company, asset, ids['plan'], UUID(row['recognition_child_id']), UUID(row['acquisition_id']), BASIS, date(2026, 10, 1), date(2026, 10, 1), START, Jsonb(data)))
                c.execute('INSERT INTO lajur.audit_rencana_susut_kandidat(perusahaan_id,aset_id,id,permintaan_id,pengguna_id,aksi,payload,waktu)VALUES(%s,%s,%s,%s,%s,%s,%s,%s)', (company, asset, ids['plan'], ids['key'], actor, 'mulai', Jsonb(payload), MODELED))
                got = c.execute(BINDING_SQL, (company, asset)).fetchall()
                assert len(got) == 1 and got[0][0]['plan']['basis'] == BASIS
                binding = got[0][0]
                fp = c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')", (Jsonb(binding),)).fetchone()[0]
                review = dict(alasan=data['alasan'], referensi='QA74 metadata seed NOT historical UI', fingerprint=fp, revisi='0', kebijakan='garis_lurus_bulan_penuh', konfirmasi_tanggal='ditinjau', konfirmasi_aktivasi='ditinjau')
                review_payload = dict(aset=str(asset), aksi='review_susut', data=review)
                c.execute('INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id,waktu)VALUES(%s,%s,%s,%s,%s,%s,%s)', (company, ids['review_key'], actor, 'posting_susut', Jsonb(review_payload), ids['review'], MODELED))
                c.execute('INSERT INTO lajur.review_susut_posting_kandidat(perusahaan_id,aset_id,id,revisi,permintaan_id,pengguna_id,payload,binding,waktu)VALUES(%s,%s,%s,1,%s,%s,%s,%s,%s)', (company, asset, ids['review'], ids['review_key'], actor, Jsonb(review_payload), Jsonb(binding), MODELED))
                c.execute('INSERT INTO lajur.jadwal_susut63(perusahaan_id,aset_id,id,versi,rencana_id,review_id,diaktifkan_oleh,aturan,hari,pertama,jumlah_bulan,waktu)VALUES(%s,%s,%s,1,%s,%s,%s,%s,20,%s,96,%s)', (company, asset, ids['job'], ids['plan'], ids['review'], actor, 'tanggal20_bulan_berjalan_v1', dates[0], MODELED))
                bindings[str(asset)] = dict(binding=binding, fingerprint=fp, variant=row['variant'], identities=ids, original_source_written_at=child['waktu'], original_journal_posted_at=journal['diposting_pada'])
            c.execute('SET CONSTRAINTS ALL IMMEDIATE')
            uncommitted = snapshot(c)
            assert {name for name in before['tables'] if before['tables'][name] != uncommitted['tables'][name]} == set(DELTA)
            assert all(uncommitted['tables'][name]['count'] == before['tables'][name]['count'] + delta for name, delta in DELTA.items())
            assert before['sequences'] == uncommitted['sequences']
            write(out / 'uncommitted-metadata-only.json', dict(snapshot=uncommitted, expected_row_deltas=DELTA, assets=bindings, actual_server_today=today, modeled_activation_at=MODELED, start=START))
            report.update(status='COMMIT_ATTEMPTED_METADATA65_HISTORY74', commit_attempted=True)
            write(out / 'report.json', report)
        report.update(status='COMMIT_OBSERVED_METADATA65_HISTORY74_WORKER_OFF', commit_observed=True)
        write(out / 'report.json', report)
        with principal(h['human_role']) as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            assert gate.ready(c)
            for _, asset, _ in prepared:
                public = c.execute('SELECT lajur.snapshot_review_susut62(%s)', (asset,)).fetchone()[0]
                expected = bindings[str(asset)]
                assert public['binding'] == expected['binding'] and public['fingerprint'] == expected['fingerprint'] and public['revisi'] == 1
                status = c.execute('SELECT lajur.status_susut_aset63(%s)', (asset,)).fetchone()[0]
                assert status['status'] == 'aktif' and status['ordinal_berikutnya'] == 1 and status['tanggal_berikutnya'] == '2026-10-20'
                write(out / ('public-' + expected['variant'] + '.json'), dict(snapshot=public, status=status))
        expected_queues = json.loads(json.dumps(before_queues))
        assert len(expected_queues['b']) + 2 <= 10
        expected_queues['b'] += [dict(akar=str(asset), versi=1, ordinal=1, tanggal='2026-10-20') for _, asset, _ in prepared]
        observed = queues()
        key = lambda item: (item['tanggal'], item['akar'])
        assert all(sorted(observed[name], key=key) == sorted(expected_queues[name], key=key) for name in ('a', 'b'))
        write(out / 'public-system-queues-no-dispatch.json', observed)
        with admin() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            after = snapshot(c)
        assert after == uncommitted
        write(out / 'after.json', after)
        report.update(status='PASS_METADATA65_HISTORY74_SEED_ONLY_NO_WORKER_OR_JOURNAL', changed_tables=DELTA, added_rows=12, all_other_table_hashes_equal=True, sequences_unchanged=True, all_connections_closed=True)
        write(out / 'report.json', report)
        print(json.dumps({k: report[k] for k in ('status', 'operation', 'added_rows', 'financial_calls', 'worker_dispatch', 'all_connections_closed')}))
    except BaseException as error:
        report.update(status='STOP_RECONCILE_METADATA65_HISTORY74_NO_RETRY', error_type=type(error).__name__, sqlstate=getattr(error, 'sqlstate', None), all_connections_closed=True)
        if report.get('commit_attempted') and not report.get('commit_observed'):
            report['status'] = 'UNKNOWN_METADATA65_HISTORY74_COMMIT_NO_RETRY'
        write(out / 'report.json', report)
        raise


if __name__ == '__main__':
    assert len(sys.argv) == 2, 'Run only after root review, inside exact owned fixture, with ASSET74-HISTORY-SOURCE.json'
    main(sys.argv[1])
