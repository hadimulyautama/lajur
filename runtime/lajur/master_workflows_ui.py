"""Accessible local master profiles, hierarchy, rack history and original help."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from . import accounting as ac
from . import configuration as cfg
from . import history
from . import master_workflows as mw
from . import operations_ui as ui
from . import views as v
from .security import AccessDenied

UIResult = ui.UIResult
PLURAL = {"accounts": "account", "contacts": "contact", "racks": "rack", "groups": "group"}
LABELS = {
    "accounts": "Daftar akun & histori",
    "contacts": "Profil kontak",
    "racks": "Rak gudang",
    "groups": "Grup kontak",
}


def _reader(actor: sqlite3.Row) -> None:
    if not actor or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Keanggotaan perusahaan aktif diperlukan.")


def _tabs() -> str:
    return (
        '<nav class="tabs" aria-label="Master lanjutan">'
        + "".join(v.link("/master/" + path, label) for path, label in LABELS.items())
        + "</nav>"
    )


def _version_rows(versions: list[dict[str, Any]]) -> list[list[str]]:
    rows = []
    for version in versions:
        snapshot = version["snapshot"]
        rows.append(
            [
                str(version["revision"]),
                v.h(version["created_at"]),
                v.h(version["actor_name"]),
                "<details><summary>Lihat snapshot</summary><pre>"
                + v.h(json.dumps(snapshot, indent=2, ensure_ascii=False, sort_keys=True))
                + "</pre></details>",
            ]
        )
    return rows


def _account_history_panel(
    title: str, record_id: str, params: dict[str, str], page: history.Page, stream: str
) -> str:
    parameter = stream + "_page"
    query = {
        **history.account_navigation_params(params, params.get("origin", "/accounts")),
        "origin": params.get("origin", "/accounts"),
        "identity_page": params.get("identity_page", "1"),
        "hierarchy_page": params.get("hierarchy_page", "1"),
    }

    def target(number: int) -> str:
        return "/master/accounts/" + record_id + "?" + ui.urlencode({**query, parameter: number})

    label = "identitas" if stream == "identity" else "hierarki"
    first = (page.number - 1) * page.size + 1 if page.total else 0
    last = min(page.number * page.size, page.total)
    pager = (
        '<div class="panel-heading"><span role="status">Baris '
        + str(first)
        + "–"
        + str(last)
        + " dari "
        + str(page.total)
        + '</span><nav class="account-history-pager" aria-label="Halaman histori '
        + label
        + ' akun">'
    )
    if page.number > 1:
        pager += v.link(target(1), "Awal", "button secondary") + v.link(
            target(page.number - 1), "← Sebelumnya", "button secondary"
        )
    pager += "<span>Halaman " + str(page.number) + " / " + str(page.pages) + "</span>"
    if page.number < page.pages:
        pager += v.link(target(page.number + 1), "Berikutnya →", "button secondary") + v.link(
            target(page.pages), "Akhir", "button secondary"
        )
    return (
        '<section class="panel"><div class="panel-heading"><h2>'
        + v.h(title)
        + "</h2></div>"
        + v.table(["Revisi", "Waktu UTC", "Pengguna", "Snapshot tersimpan"], _version_rows(page.items))
        + pager
        + "</nav></div></section>"
    )


def _history(conn: sqlite3.Connection, kind: str, record_id: str, params: dict[str, str]) -> str:
    headings = ["Revisi", "Waktu UTC", "Pengguna", "Snapshot tersimpan"]
    if kind == "account":
        identity = mw.account_version_page(conn, record_id, "identity", params.get("identity_page", "1"))
        hierarchy = mw.account_version_page(conn, record_id, "hierarchy", params.get("hierarchy_page", "1"))
        return (
            "<p>Revisi identitas/arsip dan hierarki dicatat terpisah, 25 versi per halaman. Waktu adalah waktu pencatatan UTC; snapshot tidak mengubah jurnal. CSV daftar berisi metadata saat ini, bukan histori versi.</p>"
            + _account_history_panel(
                "Histori identitas / arsip akun", record_id, params, identity, "identity"
            )
            + _account_history_panel("Histori hierarki akun", record_id, params, hierarchy, "hierarchy")
        )
    return ui.panel(
        "Histori versi lanjutan",
        headings,
        _version_rows(mw.history(conn, kind, record_id)),
    )


def _index(conn: sqlite3.Connection, actor: sqlite3.Row, section: str, params: dict[str, str]) -> UIResult:
    page = history.page_records(conn, section, params)
    records = [mw.get_profile(conn, PLURAL[section], row["id"]) for row in page.items]
    rows = []
    for item in records:
        base = item["base"]
        name = base["name"]
        rows.append(
            [
                v.link(
                    v.account_detail_url(item["id"], params, "/master/accounts")
                    if section == "accounts"
                    else "/master/" + section + "/" + item["id"],
                    base["code"],
                ),
                v.h(name),
                v.badge("Aktif" if item["active"] else "Arsip", "mint" if item["active"] else "amber"),
                str(item["revision"]),
            ]
        )
        if section == "accounts":
            rows[-1].append(v.h(ac.KINDS[base["kind"]]))
            parent = (
                conn.execute("SELECT id,code,name FROM accounts WHERE id=?", (base["parent_id"],)).fetchone()
                if base["parent_id"]
                else None
            )
            rows[-1].append(
                v.link("/master/accounts/" + parent["id"], parent["code"] + " · " + parent["name"])
                if parent
                else "Akun utama"
            )
    actions = (
        ui.action_link("/master/groups/new", "+ Grup kontak", actor)
        if section == "groups"
        else v.link(
            "/accounts?" + ui.urlencode(history.account_params(params))
            if section == "accounts"
            else "/contacts"
            if section == "contacts"
            else "/inventory",
            "Master dasar",
            "button secondary",
        )
    )
    if section == "accounts":
        actions += v.link(
            "/accounts/tree?" + ui.urlencode(history.account_params(params)), "Pohon akun", "button secondary"
        )
        actions += v.link(
            "/accounts/print?" + ui.urlencode(history.account_params(params)),
            "Cetak metadata akun",
            "button secondary",
        )
    content = (
        v.page_heading(
            "MASTER / HISTORI",
            LABELS[section],
            "Master arsip dan seluruh versi tetap dapat dibaca. Perubahan tidak menulis ulang dokumen/jurnal terdahulu.",
            actions,
        )
        + _tabs()
    )
    content += "<p>Tanggal mengikuti pembuatan master UTC, termasuk arsip.</p>" + history.filters(
        "/master/" + section,
        params,
        v.account_filters(params)
        if section == "accounts"
        else v.contact_filters(conn, params)
        if section == "contacts"
        else "",
    )
    content += ui.panel(
        str(page.total) + " master ditemukan",
        ["Kode", "Nama", "Status", "Revisi lanjutan"]
        + (["Kategori", "Induk"] if section == "accounts" else []),
        rows,
    )
    content += history.pager("/master/" + section, params, page) + v.link(
        "/"
        + ("master/" + section if section in {"racks", "groups"} else section)
        + "/export.csv?"
        + ui.urlencode(params),
        "Ekspor seluruh hasil filter",
        "button secondary",
    )
    return UIResult(LABELS[section], content, "Master lanjutan")


def _display(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    section: str,
    record_id: str,
    csrf: str,
    params: dict[str, str],
) -> UIResult:
    kind = PLURAL[section]
    item = mw.get_profile(conn, kind, record_id)
    base, payload = item["base"], item["payload"]
    action = "hierarchy" if kind == "account" else "profile" if kind == "contact" else "edit"
    actions = (
        ui.action_link(
            "/master/" + section + "/" + record_id + "/" + action,
            "Ubah induk / keterangan" if kind == "account" else "Ubah " + LABELS[section].lower(),
            actor,
        )
        if item["active"] or kind in {"rack", "group"}
        else ""
    )
    if kind == "contact" and item["active"]:
        actions += ui.action_link("/master/contacts/" + record_id + "/edit", "Ubah identitas / arsip", actor)
    content = (
        v.page_heading(
            "MASTER / RINCIAN",
            base["name"],
            base["code"]
            + (" · revisi hierarki " if kind == "account" else " · revisi ")
            + str(item["revision"])
            + (" · arsip" if not item["active"] else ""),
            actions,
        )
        + _tabs()
    )
    details = [
        ["Kode", v.h(base["code"])],
        ["Nama", v.h(base["name"])],
        ["Status", "Aktif" if item["active"] else "Arsip"],
    ]
    if kind == "account":
        origin = params.get("origin", "/accounts")
        if origin not in {"/accounts", "/master/accounts", "/accounts/tree"}:
            raise ac.ValidationError("Tujuan kembali akun tidak valid.")
        content += (
            "<p>"
            + v.link(
                origin + "?" + ui.urlencode(history.account_navigation_params(params, origin)),
                "← Kembali ke daftar akun",
                "button secondary",
            )
            + "</p>"
        )
        identity_master = cfg.get_master(conn, "accounts", record_id)
        parent = (
            conn.execute("SELECT code,name FROM accounts WHERE id=?", (base["parent_id"],)).fetchone()
            if base["parent_id"]
            else None
        )
        details += [
            ["ID lokal", v.h(record_id)],
            ["Kategori", v.h(ac.KINDS[base["kind"]])],
            ["Induk", v.h(parent["code"] + " · " + parent["name"]) if parent else "Akun utama"],
            ["Revisi identitas / arsip", str(identity_master["revision"])],
            ["Revisi hierarki", str(item["revision"])],
        ]
        content += ui.panel("Identitas akun", ["Field", "Nilai"], details)
        content += (
            '<section class="panel editor" data-account-id-copy><label for="account-id-value">ID akun</label>'
            '<input id="account-id-value" readonly value="'
            + v.h(record_id)
            + '" aria-describedby="account-id-hint account-id-status">'
            '<button type="button" data-copy-account-id aria-describedby="account-id-status">Salin ID akun</button>'
            '<p id="account-id-hint">ID juga dapat dipilih untuk disalin secara manual.</p>'
            '<p id="account-id-status" role="status" aria-live="polite" data-copy-status></p></section>'
        )
        content += v.link(
            "/accounts/tree?" + ui.urlencode({**history.account_params(params), "parent_id": record_id}),
            "Lihat anak langsung",
            "button secondary",
        )
        identity_description = identity_master["metadata"].get("description", "")
        if identity_description:
            content += ui.panel(
                "Keterangan identitas akun", ["Field", "Nilai"], [["Keterangan", v.h(identity_description)]]
            )
        ledger = ui.url("/catalog/buku-besar", account_id=record_id)
        if v.can_read(ledger):
            content += "<p>" + v.link(ledger, "Telusuri buku besar akun →") + "</p>"
    elif kind == "contact":
        details += [
            ["Jenis", v.h(base["kind"])],
            ["Email", v.h(base["email"])],
            ["Alamat dasar", v.h(base["address"])],
            ["Telepon", v.h(payload.get("phone", ""))],
            ["Narahubung", v.h(payload.get("contact_person", ""))],
            ["Catatan", v.h(payload.get("note", ""))],
        ]
        details += [
            ["Legal · " + key.replace("_", " "), v.h(value)]
            for key, value in payload.get("legal", {}).items()
        ]
        for key, label in [
            ("billing_address", "Alamat penagihan"),
            ("shipping_address", "Alamat pengiriman"),
        ]:
            details.append([label, v.h(", ".join(value for value in payload.get(key, {}).values() if value))])
        content += ui.panel("Identitas kontak", ["Field", "Nilai"], details)
        metadata = cfg.get_master(conn, "contacts", record_id)["metadata"]
        legacy = [
            (key, metadata[key]) for key in ("phone", "tax_id", "shipping_address") if metadata.get(key)
        ]
        if legacy:
            content += ui.panel(
                "Metadata kontak terdahulu · belum dipetakan ke profil terstruktur",
                ["Field lama", "Nilai asli"],
                [[v.h(key), v.h(value)] for key, value in legacy],
            )
        content += ui.panel(
            "Rekening kontak · metadata, bukan instruksi transfer",
            ["Bank", "Nomor rekening", "Nama pemilik", "Mata uang"],
            [
                [v.h(bank[key]) for key in ["bank_name", "account_number", "account_holder", "currency"]]
                for bank in payload.get("bank_accounts", [])
            ],
        )
        groups = []
        for group_id in payload.get("group_ids", []):
            group = mw.get_profile(conn, "group", group_id)
            groups.append(
                [
                    v.link("/master/groups/" + group_id, group["base"]["name"]),
                    "Aktif" if group["active"] else "Arsip",
                ]
            )
        content += ui.panel("Grup kontak", ["Grup", "Status"], groups)
        restore = "/master/contacts/" + record_id + "/restore"
        if not item["active"] and actor["role"] != "viewer" and v.can_write(restore):
            revision = cfg.get_master(conn, "contacts", record_id)["revision"]
            content += (
                '<section class="panel editor"><h2>Batalkan arsip kontak</h2><p>Mengaktifkan master untuk transaksi baru; jurnal dan histori lama tetap utuh.</p><form method="post" action="'
                + v.h(restore)
                + '">'
                + v.hidden(csrf)
                + '<input type="hidden" name="revision" value="'
                + str(revision)
                + '"><button type="submit" class="button primary">Batalkan arsip kontak</button></form></section>'
            )
        content += (
            '<section class="panel editor"><h2>Histori dokumen sesuai izin modul</h2><p>Nominal dan dokumen keuangan dibuka melalui pemeriksaan izin penjualan, pembelian atau buku utama yang sesuai.</p>'
            + v.link("/history/contacts/" + record_id, "Telusuri histori kontak →", "button secondary")
            + "</section>"
        )
    elif kind == "rack":
        warehouse = conn.execute(
            "SELECT code,name FROM inventory_warehouses WHERE id=?", (base["warehouse_id"],)
        ).fetchone()
        details.append(
            [
                "Gudang tetap",
                v.link("/warehouses/" + base["warehouse_id"], warehouse["code"] + " · " + warehouse["name"]),
            ]
        )
        content += ui.panel("Identitas rak", ["Field", "Nilai"], details)
    else:
        content += ui.panel("Grup kontak", ["Field", "Nilai"], details)
        members = []
        for row in conn.execute("SELECT entity_id FROM master_workflow_profiles WHERE entity_kind='contact'"):
            contact = mw.get_profile(conn, "contact", row[0])
            if record_id in contact["payload"].get("group_ids", []):
                members.append(
                    [
                        v.link("/master/contacts/" + contact["id"], contact["base"]["name"]),
                        "Aktif" if contact["active"] else "Arsip",
                    ]
                )
        content += ui.panel("Anggota (termasuk arsip)", ["Kontak", "Status"], members)
    if payload.get("description") or payload.get("note"):
        content += (
            '<section class="panel editor"><h2>Catatan</h2><p>'
            + v.h(payload.get("description") or payload.get("note"))
            + "</p></section>"
        )
    content += _history(conn, kind, record_id, params)
    return UIResult(base["name"], content, "Master lanjutan")


def _contact_fields(conn: sqlite3.Connection, data: dict[str, Any]) -> str:
    fields = '<div class="form-grid">'
    fields += ui.entry("Telepon", "phone", data, required=False) + ui.entry(
        "Narahubung", "contact_person", data, required=False
    )
    fields += ui.choose(
        "Jenis legal",
        "legal_entity_type",
        [("person", "Perorangan"), ("business", "Badan usaha")],
        data,
        required=False,
    )
    for key, label in [
        ("legal_name", "Nama legal"),
        ("tax_id", "NPWP 15/16 digit"),
        ("national_id", "NIK 16 digit"),
    ]:
        fields += ui.entry(label, "legal_" + key, data, required=False)
    fields += "</div>"
    for prefix, label in [("billing_address", "Alamat penagihan"), ("shipping_address", "Alamat pengiriman")]:
        fields += "<fieldset><legend>" + label + '</legend><div class="form-grid">'
        for key, label in [
            ("line1", "Alamat baris 1"),
            ("line2", "Alamat baris 2"),
            ("city", "Kota/kabupaten"),
            ("province", "Provinsi"),
            ("postal_code", "Kode pos"),
            ("country", "Negara (ISO 2 huruf)"),
        ]:
            fields += ui.entry(
                label, prefix + "_" + key, data, "ID" if key == "country" else "", required=False
            )
        fields += "</div></fieldset>"
    fields += "<fieldset><legend>Grup kontak</legend>"
    for group in conn.execute("SELECT * FROM contact_groups ORDER BY name"):
        if not group["active"] and not data.get("group_" + group["id"]):
            continue
        checked = "checked" if data.get("group_" + group["id"]) else ""
        fields += f'<label><input type="checkbox" name="group_{v.h(group["id"])}" value="1" {checked}>{v.h(group["name"])}{" (arsip · sudah terhubung)" if not group["active"] else ""}</label>'
    fields += '</fieldset><h2>Rekening kontak</h2><p>Metadata sintetis saja; penyimpanan tidak menjalankan transfer.</p><div class="line-editor" data-line-editor><div data-rows>'
    for bank in data.get("banks") or [{}]:
        fields += '<div class="line-row">'
        for key, label in [
            ("bank_name", "Bank"),
            ("account_number", "Nomor rekening (teks)"),
            ("account_holder", "Nama pemilik"),
        ]:
            fields += ui.entry(label, "line_" + key, {"line_" + key: bank.get(key, "")}, required=False)
        fields += '<button class="remove-line" type="button" aria-label="Hapus rekening">×</button></div>'
    fields += (
        '</div><button class="button secondary" type="button" data-add-line>+ Tambah rekening</button></div>'
    )
    return fields + ui.area("Catatan", "note", data, required=False)


def _form(
    conn: sqlite3.Connection,
    csrf: str,
    section: str,
    record_id: str | None,
    data: dict[str, Any],
    error: str = "",
) -> UIResult:
    kind = PLURAL[section]
    item: dict[str, Any] = (
        mw.get_profile(conn, kind, record_id)
        if record_id
        else {"revision": 0, "base": {}, "payload": {}, "active": True}
    )
    defaults = {
        **item["base"],
        **item["payload"],
        "active": "1" if item["active"] else "0",
        "revision": str(item["revision"]),
    }
    if kind == "contact":
        payload = item["payload"]
        for prefix in ["legal", "billing_address", "shipping_address"]:
            defaults.update({prefix + "_" + key: value for key, value in payload.get(prefix, {}).items()})
        defaults.update({"group_" + group_id: "1" for group_id in payload.get("group_ids", [])})
        defaults["banks"] = payload.get("bank_accounts", [])
        if error:
            defaults = {key: value for key, value in defaults.items() if not key.startswith("group_")}
    entered = {**defaults, **data}
    fields = '<input type="hidden" name="revision" value="' + v.h(entered["revision"]) + '">'
    action = "hierarchy" if kind == "account" else "profile" if kind == "contact" else "edit"
    path = "/master/" + section + ("/" + record_id + "/" + action if record_id else "/new")
    cancel = "/master/" + section + ("/" + record_id if record_id else "")
    if kind == "account":
        parents = [
            (row["id"], row["base"]["code"] + " · " + row["base"]["name"])
            for row in mw.account_tree(conn)
            if row["id"] != record_id and row["active"] and row["base"]["kind"] == item["base"]["kind"]
        ]
        fields += ui.choose("Induk akun (kosong = akun utama)", "parent_id", parents, entered, required=False)
        fields += "<p>Kategori induk harus sama; siklus ditolak server. Saldo/jurnal akun tetap melekat pada identitas akun asal.</p>"
        fields += ui.area("Keterangan hierarki", "description", entered, required=False)
    elif kind == "contact":
        fields += _contact_fields(conn, entered)
    else:
        fields += (
            '<div class="form-grid">'
            + ui.entry("Kode", "code", entered)
            + ui.entry("Nama", "name", entered)
            + ui.choose("Status", "active", [("1", "Aktif"), ("0", "Arsip")], entered)
            + "</div>"
            + ui.area("Keterangan", "description", entered, required=False)
        )
        if kind == "rack":
            fields += "<p>Gudang rak tidak dipindah saat edit. Buat rak baru untuk lokasi gudang lain; histori versi tetap tersedia.</p>"
    return ui.form(
        ("Ubah induk / keterangan" if kind == "account" else "Ubah " + LABELS[section].lower())
        if record_id
        else "Buat grup kontak",
        "Revisi diverifikasi server agar perubahan pengguna lain tidak tertimpa.",
        csrf,
        path,
        fields,
        entered,
        cancel,
        "Simpan versi",
        error,
    )


def _contact_values(values: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    columns = values.get("_columns", {})
    keys = ["bank_name", "account_number", "account_holder"]
    count = len(columns.get("line_bank_name", []))
    if any(len(columns.get("line_" + key, [])) != count for key in keys):
        raise ac.ValidationError("Kolom rekening tidak seimbang.")
    banks = [{key: str(columns["line_" + key][index]) for key in keys} for index in range(count)]
    banks = [bank | {"currency": "IDR"} for bank in banks if any(bank.values())]
    profile: dict[str, Any] = {key: str(values.get(key, "")) for key in ["phone", "contact_person", "note"]}
    profile["legal"] = {
        key: str(values.get("legal_" + key, ""))
        for key in ["entity_type", "legal_name", "tax_id", "national_id"]
    }
    for prefix in ["billing_address", "shipping_address"]:
        profile[prefix] = {
            key: str(values.get(prefix + "_" + key, ""))
            for key in ["line1", "line2", "city", "province", "postal_code", "country"]
        }
    profile["group_ids"] = [
        key.removeprefix("group_") for key, value in values.items() if key.startswith("group_") and value
    ]
    profile["bank_accounts"] = banks
    return profile, banks


def _help(params: dict[str, str], slug: str | None = None) -> UIResult:
    if slug:
        article = next((item for item in mw.help_articles() if item["id"] == slug), None)
        if not article:
            raise LookupError()
        content = v.page_heading(
            "BANTUAN / " + article["category"].upper(),
            article["title"],
            "Panduan asli Lajur untuk perilaku lokal yang diimplementasikan.",
            v.link("/help", "← Semua bantuan", "button secondary"),
        )
        content += '<article class="panel editor"><p>' + v.h(article["body"]) + "</p></article>"
        return UIResult(article["title"], content, "Bantuan")
    articles = mw.help_articles(params.get("q", ""), params.get("category", ""))
    content = v.page_heading(
        "BANTUAN / LOKAL",
        "Bantuan & pertanyaan umum",
        "Panduan ringkas yang sesuai fungsi lokal. Tidak ada data atau pertanyaan yang dikirim ke layanan eksternal.",
    )
    content += (
        '<form class="report-filters" method="get" action="/help">'
        + ui.entry("Cari bantuan", "q", params, required=False)
        + ui.choose(
            "Topik",
            "category",
            [(key, key) for key in sorted({item["category"] for item in mw.help_articles()})],
            params,
            required=False,
        )
        + '<button class="button primary" type="submit">Cari bantuan</button></form>'
    )
    content += ui.panel(
        str(len(articles)) + " panduan ditemukan",
        ["Panduan", "Topik"],
        [[v.link("/help/" + item["id"], item["title"]), v.h(item["category"])] for item in articles],
    )
    return UIResult("Bantuan", content, "Bantuan")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> UIResult | None:
    # Existing basic-master creation posts to /master/{accounts,contacts,products}
    # and opens /master/new. Keep that established route contract intact.
    if path in {"/master/new", "/master/products"} or (
        method == "POST" and path in {"/master/accounts", "/master/contacts"}
    ):
        return None
    if path not in {"/master", "/help"} and not path.startswith(("/master/", "/help/")):
        return None
    _reader(user)
    if path == "/master":
        return UIResult(redirect="/master/accounts")
    if path == "/help" or path.startswith("/help/"):
        return (
            _help(params, path.removeprefix("/help/") if path != "/help" else None)
            if method == "GET"
            else UIResult(
                status="405 Method Not Allowed",
                content="<p>Bantuan hanya dibaca.</p>",
                headers=[("Allow", "GET")],
            )
        )
    match = re.fullmatch(
        r"/master/(accounts|contacts|racks|groups)(?:/([^/]+)(?:/(hierarchy|profile|edit))?)?", path
    )
    if not match:
        raise LookupError()
    section, record_id, action = match.groups()
    if not record_id:
        if method != "GET":
            return UIResult(
                status="405 Method Not Allowed",
                content="<p>Gunakan form perubahan master.</p>",
                headers=[("Allow", "GET")],
            )
        return _index(conn, user, section, params)
    creating = record_id == "new" and section == "groups" and not action
    expected_action = "hierarchy" if section == "accounts" else "profile" if section == "contacts" else "edit"
    if not action and not creating:
        if method != "GET":
            return UIResult(
                status="405 Method Not Allowed",
                content="<p>Gunakan form perubahan master.</p>",
                headers=[("Allow", "GET")],
            )
        return _display(conn, user, section, record_id, csrf, params)
    if not creating and action != expected_action:
        raise LookupError()
    target_id = None if creating else record_id
    destination = "/master/" + section + "/{id}"
    if method == "GET":
        data, result = ui._intent(conn, path, params, user, destination)
        return result or _form(conn, csrf, section, target_id, data)
    if method != "POST":
        return UIResult(
            status="405 Method Not Allowed",
            content="<p>Metode tidak didukung.</p>",
            headers=[("Allow", "GET, POST")],
        )
    data = ui._clean(values)
    entered = dict(values)
    try:
        if section == "contacts":
            data["profile"], entered["banks"] = _contact_values(values)
        if target_id:
            data[PLURAL[section] + "_id"] = target_id
        service = {
            "accounts": mw.update_account_hierarchy,
            "contacts": mw.update_contact_profile,
            "racks": mw.update_rack,
            "groups": mw.save_group,
        }[section]
        result_id = service(conn, user, data, str(values.get("key", "")))
    except (ac.ValidationError, sqlite3.IntegrityError) as error:
        return _form(
            conn,
            csrf,
            section,
            target_id,
            entered,
            str(error)
            if isinstance(error, ac.ValidationError)
            else "Kode/relasi master tidak valid atau sudah dipakai.",
        )
    return UIResult(redirect=destination.replace("{id}", result_id))
