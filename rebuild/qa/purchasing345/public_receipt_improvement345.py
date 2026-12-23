"""One NEW native public-entry P2 test, prepared only; no CLI or provisioning.
Only a scoped, actually admitted ExistingFixtureFactory may inject connections.
No stubs, owner-as-actor, private mapping setter, installation or old permit.
Commercial synthetic facts are retained under the admitted append-only lifecycle.
"""
from uuid import uuid4
from psycopg.types.json import Jsonb

BASIS = "lajur._basis_serah_terima_aset77(uuid,uuid,integer,integer,date,text,text,jsonb,integer)"
AFTER = "6fc3f1e57c4e13cfa4087b9d2882df91a661b7a53c97bc881f8168a68fc3acf2"
MESSAGE = "Serah terima perbaikan aset yang sudah ada belum dapat diakui sebelum tagihan; aset baru tidak dibuat"

class TestHold(RuntimeError):
    pass

def need(value, message):
    if not value:
        raise TestHold(message)

def one(c, query, args=()):
    row = c.execute(query, args).fetchone()
    need(row is not None, "missing real query result")
    return row[0]

# Observations are private integrity diagnostics, not actor SELECT grants.
# This finite list is sourced from the existing full native catalogue.
FINANCIAL_TABLES = (
    "jurnal", "baris_jurnal", "aset_register", "peristiwa_pembelian_aset65",
    "pengakuan_serah_terima77", "unit_serah_terima77", "sumber_adopsi_serah77",
    "unit_adopsi_serah77", "rencana_susut_aset_kandidat", "entry_susut_kandidat",
)

def effect_digest(c, include_requests):
    from psycopg import sql
    tables = FINANCIAL_TABLES + (("request_aset_kandidat",) if include_requests else ())
    return {
        name: one(c, sql.SQL(
            "SELECT encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x)"
            " ORDER BY to_jsonb(x)::text),'[]')::text,'UTF8')),'hex') FROM lajur.{} x"
        ).format(sql.Identifier(name)))
        for name in tables
    }

def expected_refusal(call):
    try:
        call()
    except Exception as err:
        need(getattr(err, "sqlstate", None) == "P0003", "wrong SQLSTATE, not P2 guard")
        need(getattr(getattr(err, "diag", None), "message_primary", None) == MESSAGE,
             "different refusal is not proof of P2 guard")
        return
    raise TestHold("mapped receipt unexpectedly accepted")

def run_receipt_improvement345(factory, case, operation, progress):
    # The genuine factory must bind the exact admitted candidate, role, company,
    # preservation and lifecycle before this test gets any actor connection.
    factory.verify_actual_binding()
    actual = factory.observe(lambda c: one(c,
        "SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex') "
        "FROM pg_proc WHERE oid=to_regprocedure(%s)", (BASIS,)))
    need(actual == AFTER, "guard344 is not installed under admitted binding")
    company = case["company"]
    parent = case["parent_asset_id"]
    accounts = case["resume_plan"]["accounts"]
    need(case["resume_plan"]["company"] == company and case["supplier_ids"],
         "missing canonical existing fixture context")
    need(factory.observe(lambda c: one(c,
        "SELECT count(*) FROM lajur.aset_register WHERE(perusahaan_id,id)=(%s,%s)",
        (company, parent))) == 1, "parent must exist in the authorized synthetic company")
    # The public mapping writer independently verifies the parent's canonical
    # recognition and not-disposed state. No private helper is called here.
    today = factory.actor_read(lambda c: one(c, "SELECT CURRENT_DATE"))
    profile = factory.actor_read(lambda c: one(c, "SELECT lajur.akun_pembelian_default77()"))
    need(profile["advance_account"] == accounts["advance"]
         and profile["payable_account"] == accounts["payable"], "existing default profile mismatch")
    names = ("document", "created", "create_key", "approved", "approve_key",
             "mapped_line", "new_line", "mapped_unit", "new_unit", "receipt",
             "receipt_key", "recognition_key")
    ids = {name: str(uuid4()) for name in names}
    reference = "QA345-P2-" + operation
    plan = dict(operation=operation, company=company, parent_asset_id=parent, ids=ids,
                scope="ONE_NEW_GENUINE_PO_MIXED_RECEIPT_P2_REFUSAL_NO_FINANCIAL_POSTING",
                retention="Retain only own synthetic commercial audit; do not alter old cases")
    factory.record_plan(plan)
    old_financial = factory.observe(lambda c: effect_digest(c, False))
    raw = {
        "pemasok": case["supplier_ids"][0], "tanggal": today.isoformat(),
        "berlaku_sampai": "", "nomor_pemasok": "", "termin": "",
        "referensi": reference, "pesan": "Synthetic P2 rejection case; not a real invoice",
        "item": [
            {"id": ids["mapped_line"], "produk": "", "nama": "QA345 improvement of existing parent",
             "jenis": "Peralatan", "merek": "", "model": "", "spesifikasi": "", "deskripsi": "",
             "jumlah": "1", "satuan": "pcs", "harga": "6"},
            {"id": ids["new_line"], "produk": "", "nama": "QA345 mixed receipt new equipment",
             "jenis": "Peralatan", "merek": "", "model": "", "spesifikasi": "", "deskripsi": "",
             "jumlah": "1", "satuan": "pcs", "harga": "2"},
        ],
        "tujuan_perbaikan": [
            {"item_id": ids["mapped_line"], "asset_id": parent,
             "kind": "kapitalisasi_sumber", "policy_reference": reference}
        ],
    }
    progress.append("new_real_PO_with_typed_improvement_mapping")
    query = "SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,%s,%s,'pesanan',%s,NULL,'')"
    need(str(factory.write("create_PO", query,
        (ids["document"], ids["created"], ids["create_key"], 0, "buat", Jsonb(raw))))
        == ids["document"], "new order identity")
    actual_version = factory.actor_read(lambda c: c.execute(
        "SELECT id,revisi,status FROM lajur.versi_dokumen_pembelian65 "
        "WHERE(perusahaan_id,dokumen_id)=(%s,%s)ORDER BY revisi DESC LIMIT 1",
        (company, ids["document"])).fetchone())
    need(actual_version is not None and str(actual_version[0]) == ids["created"]
         and actual_version[1:] == (1, "disetujui"),
         "canonical create of PO must already be approved revision1")
    mapping = factory.observe(lambda c: c.execute(
        "SELECT item_id,aset_id FROM lajur.tujuan_perbaikan_pembelian "
        "WHERE(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen)=(%s,%s,1,%s)",
        (company, ids["document"], ids["created"])).fetchall())
    need([(str(x), str(y)) for x, y in mapping] == [(ids["mapped_line"], parent)],
         "genuine current-version canonical mapping missing")
    hand = {
        "tanggal": today.isoformat(), "tanggal_penguasaan": today.isoformat(),
        "nomor_bukti": reference + "-BAST", "referensi": reference, "penguasaan": "terverifikasi",
        "unit": [
            {"id": ids["mapped_unit"], "item": ids["mapped_line"], "jumlah": "1",
             "serial": reference + "-M", "lokasi": "QA345"},
            {"id": ids["new_unit"], "item": ids["new_line"], "jumlah": "1",
             "serial": reference + "-N", "lokasi": "QA345"},
        ],
    }
    progress.append("new_real_physical_receipt_without_recognition")
    factory.write("physical_receipt", "SELECT lajur.simpan_penerimaan_pembelian65"
        "(%s,%s,%s,1,0,'catat',%s)",
        (ids["document"], ids["receipt"], ids["receipt_key"], Jsonb(hand)))
    receipt_state = factory.observe(lambda c: c.execute(
        "SELECT id,revisi,status,versi_dokumen,revisi_dokumen "
        "FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,id)=(%s,%s,%s)",
        (company, ids["document"], ids["receipt"])).fetchone())
    need(receipt_state is not None and str(receipt_state[0]) == ids["receipt"]
         and receipt_state[1:3] == (1, "diterima")
         and str(receipt_state[3]) == ids["created"] and receipt_state[4] == 1,
         "real current-version physical receipt missing")
    need(factory.observe(lambda c: one(c,
        "SELECT count(*) FROM lajur.unit_penerimaan_pembelian65 "
        "WHERE(perusahaan_id,dokumen_id,revisi)=(%s,%s,1)",
        (company, ids["document"]))) == 2, "both genuine mixed receipt units required")
    need(factory.observe(lambda c: effect_digest(c, False)) == old_financial,
         "commercial setup created financial or asset effects")
    before_refusal = factory.observe(lambda c: effect_digest(c, True))
    args = (ids["document"], ids["receipt"], 1, 1, today, "tanpa_ppn_biaya_bunga",
            accounts["grni"], Jsonb([
                {"line_id": ids["mapped_line"], "asset_account": accounts["asset"]},
                {"line_id": ids["new_line"], "asset_account": accounts["asset"]},
            ]), int(profile["revision"]), reference)
    progress.append("public_preview_refuses_whole_mixed_receipt")
    expected_refusal(lambda: factory.actor_read(lambda c: one(c,
        "SELECT lajur.pratinjau_serah_terima_aset77"
        "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", args)))
    progress.append("direct_public_save_cannot_bypass_refusal")
    # Explicit hostile-shaped API input, NOT an approved preview/fingerprint.
    # Source05 reruns guarded preview BEFORE comparing this fingerprint.
    expected_refusal(lambda: factory.write("rejected_direct_save",
        "SELECT lajur.simpan_serah_terima_aset77"
        "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (ids["recognition_key"], *args, "0" * 64)))
    need(factory.observe(lambda c: effect_digest(c, True)) == before_refusal,
         "rejected preview/save changed financial facts or left request nonce")
    need(factory.actor_read(lambda c: one(c, "SELECT lajur.akun_pembelian_default77()")) == profile,
         "default profile changed")
    return {
        "status": "PASS_ONE_NATIVE_PUBLIC_MIXED_IMPROVEMENT_RECEIPT_REFUSAL345",
        "guard_body_sha256": AFTER, "exact_SQLSTATE_and_message": True,
        "no_asset_journal_AP_depreciation_or_nonce_after_refusal": True,
        "old_financial_facts_all_companies_unchanged": True,
        "new_commercial_audit_only": True, "old_positive_tests_repeated": False,
        "application_HTTP_cases": 0, "release_ready": False,
    }
