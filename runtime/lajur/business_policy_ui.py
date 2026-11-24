"""Friendly policy settings; partial source coverage is explicit on each screen."""

from __future__ import annotations

import secrets
import sqlite3
from typing import Any

from . import accounting as ac
from . import business_policy as policy
from . import financial_classification
from . import views as v
from .configuration_ui import UIResult
from .ui_permissions import can_write


def _select(label: str, name: str, choices: list[tuple[str, str]], value: str = "") -> str:
    return v.select(label, name, choices, value)


def _switch(label: str, name: str, value: Any) -> str:
    return (
        "<label>"
        + v.h(label)
        + '<select name="'
        + v.h(name)
        + '"><option value="true"'
        + (" selected" if value else "")
        + '>Ya</option><option value="false"'
        + (" selected" if not value else "")
        + ">Tidak</option></select></label>"
    )


def _history(conn: sqlite3.Connection, section: str) -> str:
    rows = conn.execute(
        "SELECT p.*,u.name FROM company_policy_versions p JOIN users u ON u.id=p.actor_id WHERE p.section=? ORDER BY p.revision DESC",
        (section,),
    ).fetchall()
    return (
        '<section class="panel editor"><h2>Riwayat kebijakan</h2>'
        + v.table(
            ["Revisi", "Waktu UTC", "Pelaku", "Snapshot"],
            [
                [
                    str(row["revision"]),
                    v.h(row["created_at"]),
                    v.h(row["name"]),
                    "<code>" + v.h(row["snapshot_json"]) + "</code>",
                ]
                for row in rows
            ],
        )
        + "</section>"
    )


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    data: dict[str, Any],
) -> UIResult | None:
    paths = {
        "/configuration/policies",
        "/configuration/policies/sale",
        "/configuration/policies/purchase",
        "/configuration/policies/product",
        "/configuration/policies/inventory",
        "/configuration/notifications",
        "/configuration/account-mappings",
        "/configuration/distribution",
        "/configuration/membership",
        "/configuration/financial-classification",
    }
    if path not in paths:
        return None
    policy._reader(actor)
    policy._no_tenant(params)
    if method not in {"GET", "POST"}:
        return UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET, POST")])
    title = "Kebijakan perusahaan"
    error = ""
    if method == "POST":
        policy._no_tenant(data)
        try:
            if path == "/configuration/notifications":
                values = {
                    name: data.get(name, "false") for name in ["local_inbox", "email_draft", "whatsapp_draft"]
                }
                values["events"] = [
                    event for event in policy.NOTIFICATION_EVENTS if data.get("event_" + event)
                ]
                policy.save_notification_preferences(
                    conn,
                    actor,
                    {"revision": data.get("revision"), "values": values},
                    str(data.get("key", "")),
                )
            elif path == "/configuration/account-mappings":
                policy.save_account_mapping(
                    conn,
                    actor,
                    {name: data.get(name) for name in ["role", "account_id", "revision"]},
                    str(data.get("key", "")),
                )
            elif path == "/configuration/financial-classification":
                selections = {
                    name: [
                        identity
                        for identity, _ in v.account_options(conn, kind)
                        if data.get("class_" + name + "_" + identity)
                    ]
                    for name, (_, kind) in financial_classification.CATEGORIES.items()
                }
                financial_classification.save(
                    conn,
                    actor,
                    {"revision": data.get("revision"), "values": selections},
                    str(data.get("key", "")),
                )
            elif path == "/configuration/distribution":
                policy.save_distribution_settings(
                    conn,
                    actor,
                    {
                        "revision": data.get("revision"),
                        "values": {"driver_account_id": data.get("driver_account_id", "")},
                    },
                    str(data.get("key", "")),
                )
            elif path.startswith("/configuration/policies/"):
                section = path.rsplit("/", 1)[1]
                values = {name: data.get("rule_" + name, "false") for name in policy.fields(section)}
                policy.save_settings(
                    conn,
                    actor,
                    {"section": section, "revision": data.get("revision"), "values": values},
                    str(data.get("key", "")),
                )
            else:
                raise ac.ValidationError("Pilih bagian kebijakan sebelum menyimpan.")
            return UIResult(redirect=path + "?saved=1")
        except ac.ValidationError as exc:
            error = str(exc)
    html = v.page_heading(
        "PENGATURAN / KEBIJAKAN LOKAL",
        title,
        "Aturan eksplisit untuk perusahaan aktif. Default lokal bukan salinan keadaan switch sumber. Perubahan berlaku pada transaksi baru; histori tidak diposting ulang.",
    )
    html += (
        '<nav class="actions" aria-label="Bagian kebijakan">'
        + v.link("/configuration/policies/sale", "Penjualan", "button secondary")
        + v.link("/configuration/policies/purchase", "Pembelian", "button secondary")
        + v.link("/configuration/policies/product", "Produk · nama dan harga", "button secondary")
        + v.link(
            "/configuration/policies/inventory", "Inventori · material & penyesuaian", "button secondary"
        )
        + v.link("/configuration/notifications", "Preferensi notifikasi", "button secondary")
        + v.link("/configuration/product-lookup", "Pencarian produk · Simple", "button secondary")
        + v.link("/configuration/account-mappings", "Pemetaan akun", "button secondary")
        + v.link("/configuration/financial-classification", "Bunga & EBITDA", "button secondary")
        + v.link("/configuration/distribution", "Konfigurasi Distribusi", "button secondary")
        + v.link("/configuration/membership", "Status pengaturan Membership", "button secondary")
        + "</nav>"
    )
    if error:
        html += '<div class="alert error" role="alert">' + v.h(error) + "</div>"
    if path == "/configuration/policies":
        html += '<section class="panel editor"><h2>Cakupan saat ini</h2><p>Mesin penjualan/pembelian: validasi, default pajak termasuk, serta tampilan form. Bidang pada 11 subtab lain masih dipetakan dalam manifest penerimaan; tidak dinyatakan selesai hanya karena menu tersedia. FIFO tetap Averaging dan terkunci. POS/SSO/fitur gated tidak diaktifkan.</p><p>Notifikasi sumber mempunyai 16 switch yang labelnya belum teridentifikasi. Pilihan lokal memakai 16 kejadian template; kesetaraan label sumber belum terverifikasi.</p></section>'
        return UIResult(title, html, "Pengaturan")
    owner = actor["role"] == "owner" and can_write(path, data)
    if path.startswith("/configuration/policies/"):
        section = path.rsplit("/", 1)[1]
        current = policy.settings(conn, section)
        if section == "inventory":
            html += '<section class="panel editor"><h2>Alur permintaan material</h2><p>Default draf berlaku untuk permintaan baru. Permintaan lama tetap pada statusnya. Draf tidak dapat mengeluarkan stok sebelum diajukan. Modul nonaktif menahan create/edit/submit/issue baru; histori dan pengembalian tetap tersedia. Aturan ini tidak mengubah costing, mengizinkan stok negatif atau melakukan reservasi stok.</p></section>'
        if section == "product":
            html += '<section class="panel editor"><h2>Kontrol produk baru dan nama unik</h2><p>Pembanding lokal: Unicode NFKC, huruf tanpa membedakan kapital dan spasi berulang disatukan. Nama termasuk produk arsip; perusahaan lain tetap terpisah. Aktivasi ditolak bila data existing bertabrakan. Nama tersimpan dan snapshot invoice tidak diubah. Default lokal: Tidak. Ini bukan klaim pembanding/default sumber. Default lacak stok berlaku untuk produk baru; pelacakan stok tetap memerlukan izin menulis Inventori. Aturan harga beli di atas harga jual hanya memeriksa produk baru jika harga beli default diisi; harga sama dan nol eksplisit sah. Harga beli kosong tidak dianggap nol. Default lokal aturan ini: Tidak. Aktivasi tidak mengubah produk, jurnal atau HPP lama, dan tidak memblokir edit harga produk yang sudah ada. Pembaruan harga beli otomatis bersifat opt-in: hanya invoice pembelian baru dengan pajak eksklusif yang berhasil disimpan. Default memakai rata-rata neto setelah diskon per kuantitas produk, dibulatkan ke sen; pajak dan ongkir tidak masuk. Baris produk berulang digabung. Urutan simpan menentukan default terbaru, bukan tanggal transaksi. Invoice inklusif dilewati. Penawaran dan pesanan tidak mengubah default kecuali opsi tambahan untuk sisi beli/jual diaktifkan bersama aturan harga otomatis induknya. Pengiriman, retur dan pembalik tidak mengubah default. Histori/jurnal/HPP tidak dihitung ulang. Harga jual otomatis memiliki opt-in terpisah dengan kontrak neto eksklusif yang sama, hanya dari invoice penjualan baru. Harga jual default untuk transaksi berikutnya berubah tanpa menulis ulang invoice lama. Opsi penawaran/pesanan berlaku hanya saat dokumen baru berhasil disimpan, dengan basis neto eksklusif yang sama. Dokumen tetap nonposting; tidak membuat jurnal atau mutasi stok. Edit, pembatalan dan penutupan dokumen tidak mengembalikan harga lama. Default neto bukan harga bruto otomatis untuk formulir inklusif; tinjau basis pajaknya. Aturan tag konversi hanya berlaku pada konversi produk baru. Tag aktif dan nama saat posting disimpan immutable; histori lama tidak diisi ulang. Pembalik tetap dapat dijalankan tanpa memaksa tag baru. Aturan ini tidak berlaku untuk konversi satuan, produksi formula atau konversi dokumen penjualan/pembelian.</p></section>'
        values = (
            {name: policy.boolean(data.get("rule_" + name)) for name in policy.fields(section)}
            if error
            else current["values"]
        )
        html += '<form class="panel editor" method="post">' + v.hidden(
            csrf, str(data.get("key") or params.get("intent") or secrets.token_urlsafe(24))
        )
        html += (
            '<input type="hidden" name="revision" value="'
            + str(data.get("revision", current["revision"]))
            + '"><div class="form-grid">'
        )
        for name, (label, _, behavior) in policy.fields(section).items():
            if owner:
                html += _switch(
                    label
                    + " · "
                    + {"presentation": "tampilan", "validation": "validasi server", "default": "default"}[
                        behavior
                    ],
                    "rule_" + name,
                    values[name],
                )
            else:
                html += "<p>" + v.h(label) + ": " + ("Ya" if values[name] else "Tidak") + "</p>"
        html += "</div><p>Tampilan tersembunyi tidak menghapus data finansial sumber. Referensi/tag/pajak wajib tidak dapat disembunyikan. Aturan stok negatif modul inventori tetap berlaku.</p>"
        if owner:
            html += (
                '<div class="form-actions">'
                + v.link("/configuration/policies", "Batal", "button secondary")
                + '<button class="button primary" type="submit">Simpan kebijakan</button></div>'
            )
        html += "</form>" + _history(conn, section)
    elif path == "/configuration/notifications":
        current = policy.notification_preferences(conn, actor)
        values = current["values"]
        html += (
            '<form class="panel editor" method="post">'
            + v.hidden(csrf, str(data.get("key") or secrets.token_urlsafe(24)))
            + '<input type="hidden" name="revision" value="'
            + str(current["revision"])
            + '">'
        )
        for name, label in [
            ("local_inbox", "Kotak masuk lokal"),
            ("email_draft", "Draf Email lokal"),
            ("whatsapp_draft", "Draf WhatsApp lokal"),
        ]:
            html += (
                _switch(label, name, policy.boolean(data.get(name)) if error else values[name])
                if owner
                else "<p>" + label + ": " + ("Ya" if values[name] else "Tidak") + "</p>"
            )
        html += "<fieldset><legend>Kejadian lokal</legend>"
        for event, label in policy.NOTIFICATION_EVENTS.items():
            checked = bool(data.get("event_" + event)) if error else event in values["events"]
            html += (
                '<label><input type="checkbox" name="event_'
                + v.h(event)
                + '" value="1"'
                + (" checked" if checked else "")
                + (" disabled" if not owner else "")
                + ">"
                + v.h(label)
                + "</label>"
            )
        html += "</fieldset><p>Tidak mengirim Email/WhatsApp, tidak mengaktifkan push browser, dan tidak meminta token/akses notifikasi. Pilihan draf hanya mempersiapkan keluaran lokal bila workflow mendukungnya; audit/job otoritatif tidak dihapus oleh preferensi.</p>"
        if owner:
            html += '<button class="button primary" type="submit">Simpan preferensi lokal</button>'
        html += "</form>" + _history(conn, "notifications")
    elif path == "/configuration/financial-classification":
        selection = financial_classification.settings(conn)
        html += '<section class="panel editor"><h2>Klasifikasi laporan EBITDA</h2><p>Pilih akun berdasarkan pembukuan perusahaan. Bunga sumber dipakai untuk EBITDA; formula dan kategori berikut adalah kebijakan penyajian Lajur yang eksplisit. Perubahan tidak memindahkan saldo atau menulis ulang jurnal. Belum dikonfigurasi berarti EBITDA tidak diasumsikan sama dengan laba bersih.</p>'
        if owner:
            html += (
                '<form method="post">'
                + v.hidden(csrf, str(data.get("key") or secrets.token_urlsafe(24)))
                + '<input type="hidden" name="revision" value="'
                + str(data.get("revision", selection["revision"]))
                + '">'
            )
        for name, (label, kind) in financial_classification.CATEGORIES.items():
            html += "<fieldset><legend>" + v.h(label) + "</legend>"
            for identity, account_label in v.account_options(conn, kind):
                chosen = (
                    bool(data.get("class_" + name + "_" + identity))
                    if error
                    else identity in selection["values"][name]
                )
                if owner:
                    html += (
                        '<label><input type="checkbox" name="class_'
                        + name
                        + "_"
                        + v.h(identity)
                        + '" value="1"'
                        + (" checked" if chosen else "")
                        + "> "
                        + v.h(account_label)
                        + "</label>"
                    )
                elif chosen:
                    html += "<p>" + v.h(account_label) + "</p>"
            html += "</fieldset>"
        if owner:
            html += '<button class="button primary" type="submit">Simpan klasifikasi laporan</button></form>'
        html += "</section>" + _history(conn, "financial_classification")
    elif path == "/configuration/distribution":
        current = policy.distribution_settings(conn)
        html += '<section class="panel editor"><h2>Distribusi — konfigurasi saja</h2><p>Akun yang ditampilkan untuk driver dapat dipilih secara lokal. Lima operasi Champion tetap gated; pilihan ini tidak memberi izin akses driver, tidak mengubah jurnal, dan tidak mengaktifkan Zap. Rincian konfigurasi canvassing/rekap BBM masih menunggu bukti field sumber.</p>'
        if owner:
            html += (
                '<form method="post">'
                + v.hidden(csrf, str(data.get("key") or secrets.token_urlsafe(24)))
                + '<input type="hidden" name="revision" value="'
                + str(current["revision"])
                + '">'
            )
            html += _select(
                "Akun yang ditampilkan untuk driver (opsional)",
                "driver_account_id",
                v.account_options(conn),
                str(data.get("driver_account_id", current["values"]["driver_account_id"])),
            ).replace(" required>", ">")
            html += (
                '<button class="button primary" type="submit">Simpan pilihan tampilan lokal</button></form>'
            )
        else:
            html += (
                "<p>Akun pilihan: " + v.h(current["values"]["driver_account_id"] or "Belum dipilih") + "</p>"
            )
        html += "</section>" + _history(conn, "distribution")
    elif path == "/configuration/membership":
        html += '<section class="panel editor"><h2>Pengaturan Membership — parsial</h2><p>Tab Tampilan Aplikasi, Lokasi Cabang dan News terlihat pada sumber. Field individual dan aturan penyimpanannya belum terverifikasi. Belum ada kontrol simpan untuk field yang belum diketahui. Eligibility operasi member/benefit/transaksi/check-in yang menuju landing tetap unknown; modul tidak diaktifkan oleh halaman ini.</p></section>'
    else:
        html += '<section class="panel editor"><p>Mapping pusat memakai akun sistem yang dibaca mesin posting. Akun lama dan tujuan yang pernah dipakai jurnal terkunci; tidak ada pemindahan saldo/histori. AR/AP khusus disimpan melalui profil kontak dan dibekukan per dokumen. Klasifikasi bunga/EBITDA memakai halaman tersendiri; sebagian mapping khusus modul masih parsial.</p>'
        for item in policy.mapping_catalog(conn):
            account = ac.account(conn, item["account_id"]) if item["account_id"] else None
            html += (
                "<h2>"
                + v.h(item["label"])
                + "</h2><p>"
                + (
                    v.h(account["code"] + " · " + account["name"])
                    if account
                    else "Belum dibuat oleh workflow"
                )
                + (" · Terkunci: pernah digunakan jurnal" if item["locked"] else " · Belum digunakan jurnal")
                + "</p>"
            )
            section = "mapping:" + item["role"]
            row = conn.execute(
                "SELECT revision FROM company_policy_settings WHERE section=?", (section,)
            ).fetchone()
            if owner and not item["locked"]:
                html += (
                    '<form method="post">'
                    + v.hidden(csrf)
                    + '<input type="hidden" name="role" value="'
                    + item["role"]
                    + '"><input type="hidden" name="revision" value="'
                    + str(row[0] if row else 0)
                    + '">'
                )
                html += _select(
                    "Akun tujuan khusus",
                    "account_id",
                    [
                        (row["id"], row["code"] + " · " + row["name"])
                        for row in conn.execute(
                            "SELECT * FROM accounts WHERE active=1 AND kind=? AND system_role IS NULL ORDER BY code",
                            (item["kind"],),
                        )
                    ],
                )
                html += '<button class="button secondary" type="submit">Simpan mapping belum terpakai</button></form>'
        html += "</section>"
    return UIResult(title, html, "Pengaturan", status="422 Unprocessable Content" if error else "200 OK")
