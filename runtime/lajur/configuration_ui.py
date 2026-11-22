"""Server-rendered forms for tenant-local definitions, safe masters and templates."""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import configuration as cfg
from . import views as v
from .product_profiles import default_purchase_minor
from .security import AccessDenied, require_role


@dataclass
class UIResult:
    title: str = "Pengaturan lanjutan"
    content: str = ""
    current: str = "Pengaturan"
    redirect: str | None = None
    status: str = "200 OK"
    body: bytes | None = None
    content_type: str | None = None
    headers: list[tuple[str, str]] = field(default_factory=list)


# name, visible label, control kind, default, choices
FIELDS: dict[str, list[tuple[str, str, str, Any, list[tuple[str, str]]]]] = {
    "term": [("days", "Hari setelah tanggal transaksi", "number", 0, [])],
    "payment_method": [
        (
            "category",
            "Jenis (catatan, bukan koneksi provider)",
            "select",
            "transfer",
            [
                ("cash", "Tunai"),
                ("transfer", "Transfer"),
                ("card", "Kartu"),
                ("giro", "Giro"),
                ("other", "Lainnya"),
            ],
        ),
        ("note", "Catatan", "optional", "", []),
    ],
    "tax": [
        ("rate", "Tarif pajak (%)", "decimal", "0", []),
        (
            "scope",
            "Berlaku untuk",
            "select",
            "both",
            [
                ("both", "Penjualan & pembelian"),
                ("sale", "Penjualan"),
                ("purchase", "Pembelian"),
                ("withholding", "Pemotongan"),
            ],
        ),
        ("account_id", "Akun pajak tunggal lama (opsional)", "account_optional", "", []),
        ("output_account_id", "Akun pajak keluaran penjualan (liabilitas)", "liability_optional", "", []),
        ("input_account_id", "Akun pajak masukan pembelian (aset)", "asset_optional", "", []),
    ],
    "fee": [
        (
            "mode",
            "Metode biaya",
            "select",
            "percentage",
            [("percentage", "Persentase"), ("fixed", "Nominal IDR")],
        ),
        ("value", "Tarif / nominal", "decimal", "0", []),
        ("account_id", "Akun beban (opsional)", "expense_optional", "", []),
    ],
    "unit": [
        ("symbol", "Simbol satuan", "text", "unit", []),
        ("base_unit_id", "Satuan dasar (opsional)", "unit_optional", "", []),
        ("multiplier", "Jumlah dalam satuan dasar", "decimal", "1", []),
    ],
    "shipping": [
        ("service", "Layanan", "text", "Reguler", []),
        ("phone", "Telepon (opsional)", "optional", "", []),
    ],
    "tag": [("color", "Warna label (#RRGGBB)", "text", "#16624b", [])],
    "custom_field": [
        (
            "entity",
            "Digunakan pada",
            "select",
            "invoice",
            [
                (x, y)
                for x, y in [
                    ("invoice", "Tagihan penjualan"),
                    ("order", "Pemesanan"),
                    ("quote", "Penawaran"),
                    ("delivery", "Pengiriman"),
                    ("purchase", "Pembelian"),
                    ("expense", "Biaya"),
                    ("contact", "Kontak"),
                    ("product", "Produk"),
                ]
            ],
        ),
        (
            "field_type",
            "Tipe data",
            "select",
            "text",
            [
                ("text", "Teks"),
                ("number", "Angka"),
                ("date", "Tanggal"),
                ("boolean", "Ya/tidak"),
                ("select", "Pilihan"),
            ],
        ),
        ("required", "Wajib diisi", "bool", False, []),
        ("options", "Opsi pilihan (satu per baris)", "options", [], []),
    ],
    "commission": [
        (
            "mode",
            "Metode komisi",
            "select",
            "percentage",
            [("percentage", "Persentase"), ("fixed", "Nominal IDR")],
        ),
        ("value", "Tarif / nominal", "decimal", "0", []),
        (
            "basis",
            "Dasar perhitungan",
            "select",
            "revenue",
            [("revenue", "Pendapatan"), ("gross_profit", "Laba kotor")],
        ),
        ("account_id", "Akun beban (opsional)", "expense_optional", "", []),
    ],
    "variant": [
        ("options", "Nilai varian (satu per baris)", "options", [], []),
        ("required", "Wajib dipilih", "bool", False, []),
        ("multiple", "Boleh memilih lebih dari satu", "bool", False, []),
    ],
    "modifier": [
        ("options", "Pilihan modifier (satu per baris)", "options", [], []),
        ("required", "Wajib dipilih", "bool", False, []),
        ("multiple", "Boleh memilih lebih dari satu", "bool", False, []),
    ],
    "numbering": [
        (
            "document_kind",
            "Jenis dokumen",
            "select",
            "invoice",
            [
                (x, x.replace("_", " ").title())
                for x in [
                    "invoice",
                    "payment",
                    "expense",
                    "manual",
                    "reversal",
                    "opening",
                    "sale_invoice",
                    "purchase_invoice",
                    "sale_order",
                    "purchase_order",
                    "sale_quote",
                    "purchase_quote",
                    "sale_delivery",
                    "purchase_delivery",
                ]
            ],
        ),
        ("prefix", "Awalan nomor", "text", "DOC", []),
        ("padding", "Jumlah digit angka", "number", 5, []),
    ],
    "business_rule": [
        (
            "entity",
            "Alur bisnis",
            "select",
            "sale",
            [
                ("sale", "Penjualan"),
                ("purchase", "Pembelian"),
                ("expense", "Biaya"),
                ("contact", "Kontak"),
                ("product", "Produk"),
            ],
        ),
        ("allow_future_date", "Izinkan tanggal masa depan", "bool", True, []),
        ("require_reference", "Referensi wajib", "bool", False, []),
        ("require_tag", "Tag wajib", "bool", False, []),
        ("max_backdate_days", "Maksimal mundur tanggal (hari)", "number", 36500, []),
    ],
    "reminder": [
        (
            "event",
            "Peristiwa",
            "select",
            "due_date",
            [("due_date", "Jatuh tempo"), ("birthday", "Ulang tahun kontak")],
        ),
        ("days_before", "Hari sebelum peristiwa", "number", 0, []),
        ("enabled", "Aktif pada daftar pengingat lokal", "bool", True, []),
    ],
    "translation": [
        (
            "key",
            "Label dokumen",
            "select",
            "document_title",
            [
                (x, y)
                for x, y in [
                    ("document_title", "Judul dokumen"),
                    ("contact", "Kontak"),
                    ("date", "Tanggal"),
                    ("due_date", "Jatuh tempo"),
                    ("total", "Total"),
                    ("description", "Keterangan"),
                    ("signature", "Tanda tangan"),
                ]
            ],
        ),
        ("value", "Teks pengganti", "text", "", []),
    ],
    "report_layout": [
        ("heading", "Judul laporan", "text", "Laporan", []),
        ("footer", "Footer (opsional)", "optional", "", []),
        ("compact", "Tampilan ringkas", "bool", False, []),
        (
            "orientation",
            "Orientasi",
            "select",
            "portrait",
            [("portrait", "Tegak"), ("landscape", "Mendatar")],
        ),
    ],
    "barcode_layout": [
        ("heading", "Judul label", "text", "Label Produk", []),
        ("footer", "Footer (opsional)", "optional", "", []),
        ("compact", "Tampilan ringkas", "bool", True, []),
        (
            "orientation",
            "Orientasi",
            "select",
            "portrait",
            [("portrait", "Tegak"), ("landscape", "Mendatar")],
        ),
    ],
}


def textarea(label: str, name: str, value: Any, *, required: bool = True, rows: int = 6) -> str:
    return f'<label>{v.h(label)}<textarea name="{v.h(name)}" rows="{rows}" {"required" if required else ""}>{v.h(value)}</textarea></label>'


def _field(
    conn: sqlite3.Connection,
    descriptor: tuple[str, str, str, Any, list[tuple[str, str]]],
    values: dict[str, Any],
) -> str:
    name, label, type_, default, choices = descriptor
    value = values.get(name, default)
    field_name = "attr_" + name
    if type_ == "bool":
        return v.select(
            label, field_name, [("true", "Ya"), ("false", "Tidak")], "true" if cfg._bool(value) else "false"
        )
    if type_ == "select":
        return v.select(label, field_name, choices, str(value))
    if type_ in {"account", "account_optional"}:
        options = [
            (x["id"], x["code"] + " · " + x["name"])
            for x in conn.execute(
                "SELECT * FROM accounts WHERE active=1 AND kind IN ('asset','liability') ORDER BY code"
            )
        ]
        return (
            _optional_select(label, field_name, options, str(value))
            if type_ == "account_optional"
            else v.select(label, field_name, options, str(value))
        )
    if type_ in {"asset_optional", "liability_optional"}:
        return _optional_select(
            label, field_name, v.account_options(conn, type_.removesuffix("_optional")), str(value)
        )
    if type_ == "expense_optional":
        return _optional_select(label, field_name, v.account_options(conn, "expense"), str(value))
    if type_ == "unit_optional":
        return _optional_select(
            label, field_name, [(x["id"], x["name"]) for x in cfg.list_records(conn, "unit")], str(value)
        )
    if type_ == "options":
        return textarea(
            label, field_name, "\n".join(value) if isinstance(value, list) else value, required=False, rows=4
        )
    return v.input_field(
        label,
        field_name,
        value,
        "number" if type_ in {"number", "decimal"} else "text",
        'step="0.000001" min="0"'
        if type_ == "decimal"
        else 'step="1" min="0"'
        if type_ == "number"
        else 'maxlength="500"',
        required=type_ != "optional",
    )


def _optional_select(label: str, name: str, options: list[tuple[str, str]], value: str) -> str:
    return (
        f'<label>{v.h(label)}<select name="{v.h(name)}" aria-label="{v.h(label)}"><option value="">Tidak dipilih</option>'
        + "".join(
            f'<option value="{v.h(k)}" {"selected" if value == k else ""}>{v.h(title)}</option>'
            for k, title in options
        )
        + "</select></label>"
    )


def _attributes(kind: str, values: dict[str, Any]) -> dict[str, Any]:
    attrs = {}
    for name, _, type_, default, _ in FIELDS[kind]:
        value = values.get("attr_" + name, default)
        attrs[name] = value.splitlines() if type_ == "options" and isinstance(value, str) else value
    return attrs


def _intent(params: dict[str, str], values: dict[str, Any]) -> str:
    return str(values.get("key") or params.get("intent") or secrets.token_urlsafe(24))


def _require_intent(path: str, params: dict[str, str]) -> UIResult | None:
    if not params.get("intent"):
        return UIResult(redirect=path + "?" + urlencode({**params, "intent": secrets.token_urlsafe(24)}))
    if not re.fullmatch(r"[a-zA-Z0-9_-]{16,100}", params["intent"]):
        raise ac.ValidationError("Identitas form tidak valid.")
    return None


def _history(conn: sqlite3.Connection, record_id: str) -> str:
    rows = conn.execute(
        "SELECT v.revision,v.created_at,u.name FROM configuration_versions v LEFT JOIN users u ON u.id=v.actor_id WHERE record_id=? ORDER BY revision DESC",
        (record_id,),
    ).fetchall()
    return (
        '<section class="panel"><div class="panel-heading"><h2>Versi pengaturan</h2></div>'
        + v.table(
            ["Versi", "UTC", "Pelaku"],
            [[v.h(x["revision"]), v.h(x["created_at"]), v.h(x["name"])] for x in rows],
        )
        + "</section>"
    )


def _config_form(
    conn: sqlite3.Connection,
    csrf: str,
    kind: str,
    params: dict[str, str],
    values: dict[str, Any],
    record: dict[str, Any] | None = None,
) -> str:
    title = "Ubah " if record else "Tambah "
    result = v.page_heading(
        "PENGATURAN / DATA LOKAL",
        title + cfg.KINDS[kind],
        "Perubahan berversi dan hanya berlaku di perusahaan aktif.",
    )
    attributes = _attributes(kind, values) if values else record["attributes"] if record else {}
    action = f"/configuration/{v.h(record['id'])}/edit" if record else "/configuration/new"
    result += f'<form class="panel editor" method="post" action="{action}">{v.hidden(csrf, _intent(params, values))}<input type="hidden" name="kind" value="{kind}">'
    if record:
        result += f'<input type="hidden" name="revision" value="{record["revision"]}">'
    result += (
        '<div class="form-grid">'
        + v.input_field(
            "Kode",
            "code",
            values.get("code", record["code"] if record else ""),
            extra='maxlength="40"' + (" readonly" if record else ""),
        )
        + v.input_field(
            "Nama", "name", values.get("name", record["name"] if record else ""), extra='maxlength="200"'
        )
    )
    result += "".join(_field(conn, descriptor, attributes) for descriptor in FIELDS[kind]) + "</div>"
    if kind == "reminder":
        result += '<div class="alert info">Pengingat ini untuk daftar lokal. Tidak ada email atau WhatsApp dikirim, dan tidak ada layanan eksternal diaktifkan.</div>'
    if kind == "tax":
        result += '<div class="alert info">Pajak penjualan diposting ke liabilitas, pajak pembelian ke aset. Isi kedua mapping bila dipakai pada kedua sisi. Mapping tunggal lama hanya menjadi fallback pada sisi dengan kategori akun yang sesuai; tidak ditebak untuk sisi lain.</div>'
    if kind == "payment_method":
        result += '<p class="muted">Pilihan ini hanya catatan metode pada Biaya. Tidak menyimpan nomor kartu, menghubungkan provider atau mengirim pembayaran.</p>'
    if kind in {"report_layout", "barcode_layout", "variant", "modifier", "commission"}:
        result += '<p class="muted">Definisi tersimpan dan tervalidasi. Penerapan pada dokumen terkait mengikuti workflow yang mendukung definisi ini; tidak menjalankan perubahan historis.</p>'
    if kind in {"report_layout", "barcode_layout"}:
        result += "<p>" + v.link("/layouts", "Gunakan layout untuk laporan / label produk →") + "</p>"
    if kind == "modifier":
        result += '<div class="alert info">Modifier pada kasir/POS berada di luar cakupan. Definisi ini hanya metadata produk lokal; tidak mengubah harga, stok, atau jurnal penjualan. Tidak ada workflow kasir yang diaktifkan.</div>'
    result += (
        '<div class="form-actions">'
        + v.link("/configuration?" + urlencode({"kind": kind}), "Batal", "button secondary")
        + '<button class="button primary" type="submit">Simpan pengaturan</button></div></form>'
    )
    if record:
        result += _history(conn, record["id"])
    return result


def _settings_navigation() -> str:
    from hosted_feature_guard import restricted_path

    groups = [
        (
            "Perusahaan & akses",
            [
                ("/settings/company", "Profil perusahaan"),
                ("/company/users", "Anggota & peran"),
                ("/settings/api", "API & grant terbatas"),
            ],
        ),
        (
            "Kebijakan pembukuan",
            [
                ("/configuration/policies", "Alur bisnis lokal"),
                ("/configuration/account-mappings", "Pemetaan akun"),
                ("/configuration/notifications", "Preferensi notifikasi"),
            ],
        ),
        (
            "Otomasi & histori",
            [
                ("/company/jobs", "Pekerjaan & percobaan ulang"),
                ("/notifications", "Notifikasi lokal"),
                ("/configuration/reminders", "Pengingat lokal"),
            ],
        ),
        (
            "Kontrak & simulasi",
            [
                ("/billing-sandbox", "Billing sandbox lokal"),
                ("/providers", "Adapter provider simulasi"),
            ],
        ),
    ]
    return (
        '<section class="panel editor"><h2>Ruang pengaturan</h2><div class="form-grid">'
        + "".join(
            "<section><h3>"
            + v.h(title)
            + "</h3><ul>"
            + "".join("<li>" + v.link(path, label) + "</li>" for path, label in links if not restricted_path(path))
            + "</ul></section>"
            for title, links in groups
        )
        + '</div><p class="small">Setiap tujuan memeriksa izin perusahaan tersendiri. Kontrak offline dan sandbox tidak mengaktifkan layanan atau tagihan eksternal.</p></section>'
    )


def _configuration_list(
    conn: sqlite3.Connection, actor: sqlite3.Row, csrf: str, params: dict[str, str]
) -> str:
    kind = params.get("kind", "term")
    if kind not in cfg.KINDS:
        raise ac.ValidationError("Kategori pengaturan tidak ditemukan.")
    action = (
        v.link("/configuration/new?" + urlencode({"kind": kind}), "+ Tambah", "button primary")
        if actor["role"] == "owner"
        else v.badge("Baca saja")
    )
    result = v.page_heading(
        "PENGATURAN / KATALOG LOKAL",
        cfg.KINDS[kind],
        "Definisi perusahaan, versi perubahan, dan pratinjau dokumen tanpa integrasi eksternal.",
        action,
    )
    result += _settings_navigation()
    result += (
        '<form class="report-filters" method="get">'
        + v.select("Kategori", "kind", list(cfg.KINDS.items()), kind)
        + '<button class="button secondary" type="submit">Buka kategori</button>'
        + v.link("/templates", "Template dokumen →")
        + "</form>"
    )
    if kind == "reminder":
        result += (
            '<section class="panel"><div class="panel-heading"><h2>Kotak pengingat lokal</h2>'
            + v.link("/configuration/reminders", "Buka semua →")
            + "</div>"
            + _reminder_rows(conn)
            + "</section>"
        )
    rows = []
    for record in cfg.list_records(conn, kind, include_archived=True):
        edit = (
            v.link(f"/configuration/{record['id']}/edit", "Ubah")
            if record["active"] and actor["role"] == "owner"
            else "—"
        )
        archive = (
            f'<form method="post" action="/configuration/{v.h(record["id"])}/archive">{v.hidden(csrf)}<input type="hidden" name="revision" value="{record["revision"]}"><button class="text-button" type="submit">Arsipkan</button></form>'
            if record["active"] and actor["role"] == "owner"
            else ""
        )
        rows.append(
            [
                v.h(record["code"]),
                v.h(record["name"]),
                '<code class="audit-payload">'
                + v.h(json.dumps(record["attributes"], ensure_ascii=False))
                + "</code>",
                v.badge("Aktif" if record["active"] else "Arsip", "mint" if record["active"] else "neutral"),
                v.h(record["revision"]),
                edit + archive,
            ]
        )
    result += (
        '<section class="panel">'
        + v.table(["Kode", "Nama", "Rincian", "Status", "Versi", "Aksi"], rows)
        + "</section>"
    )
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Koneksi eksternal</h2></div>'
        + v.table(
            ["Integrasi", "Status", "Keterangan"],
            [
                [v.h(x["name"]), v.badge("Belum diaktifkan", "amber"), v.h(x["reason"])]
                for x in cfg.INTEGRATIONS
            ],
        )
        + "</section>"
    )
    return result


def _reminder_rows(conn: sqlite3.Connection, as_of: str | None = None) -> str:
    rows = cfg.local_reminders(conn, as_of)
    return v.table(
        ["Tanggal", "Peristiwa", "Kontak / dokumen", "Keterangan"],
        [
            [
                v.h(x["date"]),
                v.h("Jatuh tempo" if x["event"] == "due_date" else "Ulang tahun"),
                v.link(x["url"], x["title"]),
                v.h(x["description"]),
            ]
            for x in rows
        ],
    )


def _template_list(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> str:
    channel = params.get("channel", "layout")
    result = v.page_heading(
        "DOKUMEN / TEMPLATE",
        "Template & layout",
        "34 layout katalog, 16 peristiwa Email dan 16 WhatsApp. Pratinjau/unduhan lokal, tanpa pengiriman.",
    )
    result += (
        '<div class="tabs">'
        + "".join(
            v.link("/templates?" + urlencode({"channel": code}), label, "active" if channel == code else "")
            for code, label in [("layout", "Layout dokumen"), ("email", "Email"), ("whatsapp", "WhatsApp")]
        )
        + "</div>"
    )
    rows = []
    for row in cfg.list_templates(conn, channel):
        available = row["availability"] == "available"
        status = (
            "Pratinjau tersedia; operasi belum terverifikasi"
            if row.get("preview_only")
            else "Tersedia"
            if available
            else "Terkunci paket"
            if row["availability"] == "plan_gated"
            else "Kelayakan belum terbukti"
        )
        actions = (
            v.link("/templates/" + row["id"] + "/preview", "Pratinjau") if available else "Tidak dioperasikan"
        )
        if available and actor["role"] == "owner":
            actions += " · " + v.link("/templates/" + row["id"] + "/edit", "Ubah")
        rows.append(
            [
                v.h(row["name"]),
                v.badge(status, "mint" if available else "amber"),
                v.h(row["revision"]),
                actions,
            ]
        )
    return (
        result
        + '<section class="panel">'
        + v.table(["Jenis", "Bukti ketersediaan", "Versi", "Aksi"], rows)
        + "</section>"
    )


def _template_edit(
    conn: sqlite3.Connection,
    csrf: str,
    template: dict[str, Any],
    params: dict[str, str],
    values: dict[str, Any],
) -> str:
    result = v.page_heading(
        "TEMPLATE / EDITOR LOKAL",
        template["name"],
        "Teks biasa dengan placeholder terbatas. Kode HTML tidak dijalankan.",
    )
    result += f'<form class="panel editor" method="post" action="/templates/{v.h(template["id"])}/edit">{v.hidden(csrf, _intent(params, values))}<input type="hidden" name="revision" value="{template["revision"]}">'
    result += (
        v.input_field(
            "Subjek / judul", "subject", values.get("subject", template["subject"]), extra='maxlength="300"'
        )
        + "<br>"
        + textarea("Isi template", "body", values.get("body", template["body"]), rows=14)
    )
    result += (
        '<p class="muted">Placeholder: '
        + v.h(", ".join("{" + x + "}" for x in sorted(cfg.PLACEHOLDERS)))
        + '</p><div class="form-actions">'
        + v.link("/templates?" + urlencode({"channel": template["channel"]}), "Batal", "button secondary")
        + '<button class="button primary" type="submit">Simpan template</button></div></form>'
    )
    versions = conn.execute(
        "SELECT revision,created_at FROM template_versions WHERE template_id=? ORDER BY revision DESC",
        (template["id"],),
    ).fetchall()
    return (
        result
        + '<section class="panel"><div class="panel-heading"><h2>Riwayat versi</h2></div>'
        + v.table(["Versi", "UTC"], [[v.h(x["revision"]), v.h(x["created_at"])] for x in versions])
        + "</section>"
    )


def _template_preview(conn: sqlite3.Connection, template_id: str, params: dict[str, str]) -> str:
    document_id = params.get("document_id") or None
    result = cfg.preview_template(conn, template_id, document_id)
    output = v.page_heading(
        "TEMPLATE / PRATINJAU",
        result["name"],
        "Contoh sintetis" if result["synthetic_example"] else "Dokumen perusahaan aktif",
        v.link("/templates", "← Kembali", "button secondary"),
    )
    if result.get("preview_only"):
        output += '<p class="alert info" role="note">Pratinjau dan pengaturan layout gabungan pembelian tersedia. Hak operasi menggabungkan faktur pembelian belum terverifikasi; pratinjau ini tidak mengaktifkannya.</p>'
    documents = [
        (x["id"], x["number"] + " · " + x["description"][:50])
        for x in conn.execute("SELECT * FROM documents ORDER BY effective_date DESC LIMIT 100")
    ]
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='trade_documents' AND type='table'").fetchone():
        documents += [
            (x["id"], x["number"] + " · " + x["description"][:50])
            for x in conn.execute("SELECT * FROM trade_documents ORDER BY effective_date DESC LIMIT 100")
        ]
    output += (
        '<form class="report-filters" method="get">'
        + _optional_select("Dokumen (kosong = contoh sintetis)", "document_id", documents, document_id or "")
        + '<button class="button secondary" type="submit">Pratinjau</button></form>'
    )
    output += (
        '<section class="panel editor"><h2>'
        + v.h(result["subject"])
        + '</h2><pre class="document-preview">'
        + v.h(result["body"])
        + "</pre>"
        + v.link(
            "/templates/" + template_id + "/download?" + urlencode({"document_id": document_id or ""}),
            "Unduh teks",
            "button primary",
        )
        + "</section>"
    )
    return output


def _master_form(
    conn: sqlite3.Connection,
    csrf: str,
    kind: str,
    record_id: str,
    params: dict[str, str],
    values: dict[str, Any],
) -> str:
    record = cfg.get_master(conn, kind, record_id)
    data = {**record, **values}
    # Error forms keep the submitted revision. Refreshing it while retaining
    # stale fields would let a retry overwrite another editor's newer save.
    revision = v.h(data["revision"])
    if not record["active"]:
        return v.page_heading(
            "MASTER / ARSIP",
            record["name"],
            "Master sudah diarsipkan. Histori tetap tersimpan; perubahan baru tidak diizinkan.",
            v.link("/" + kind, "← Kembali ke daftar", "button secondary"),
        )
    result = v.page_heading(
        "MASTER / PERUBAHAN BERVERSI",
        "Ubah " + record["name"],
        "Field historis yang telah dipakai dilindungi. Perubahan harga/mapping berlaku untuk transaksi baru.",
    )
    result += (
        f'<form class="panel editor" method="post" action="/master/{kind}/{v.h(record_id)}/edit">{v.hidden(csrf, _intent(params, values))}<input type="hidden" name="revision" value="{revision}"><div class="form-grid">'
        + v.input_field("Nama", "name", data["name"], extra='maxlength="200"')
    )
    if kind == "accounts":
        result += v.input_field("Kode", "code", data["code"], extra='maxlength="40"') + v.select(
            "Kategori", "kind", list(ac.KINDS.items()), data["kind"]
        )
    elif kind == "contacts":
        result += (
            v.select(
                "Jenis",
                "kind",
                [("customer", "Pelanggan"), ("vendor", "Vendor"), ("other", "Lainnya")],
                data["kind"],
            )
            + v.input_field("Email (opsional)", "email", data["email"], "email", required=False)
            + v.input_field("Alamat (opsional)", "address", data["address"], required=False)
        )
    else:
        default_purchase = default_purchase_minor(record["metadata"])
        result += (
            v.input_field("SKU", "sku", data["sku"], extra='maxlength="40"')
            + v.input_field("Satuan", "unit", data["unit"], extra='maxlength="30"')
            + v.input_field(
                "Harga jual IDR",
                "price",
                data.get("price", v.decimal_value(record["price_minor"])),
                "number",
                'min="0" step="0.01"',
            )
            + v.input_field(
                "Harga beli default IDR (opsional; bukan HPP)",
                "purchase_price",
                data.get(
                    "purchase_price",
                    v.decimal_value(default_purchase) if default_purchase is not None else "",
                ),
                "number",
                'min="0" step="0.01"',
                required=False,
            )
            + v.select(
                "Akun pendapatan transaksi baru",
                "revenue_account_id",
                v.account_options(conn, "revenue"),
                data["revenue_account_id"],
            )
        )
    metadata = data.get("metadata", record["metadata"])
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except ValueError:
            metadata = record["metadata"]
    for name, label in [("description", "Deskripsi (opsional)")] + (
        [
            ("company", "Perusahaan (opsional)"),
            ("region", "Region (opsional)"),
        ]
        if kind == "contacts"
        else [("category", "Kategori produk (opsional)"), ("barcode", "Barcode (opsional)")]
        if kind == "products"
        else []
    ):
        result += v.input_field(
            label,
            "meta_" + name,
            values.get("meta_" + name, metadata.get(name, "")),
            required=False,
            extra='maxlength="2000"',
        )
    if kind == "products":
        for field, label in (("sale_enabled", "Boleh dijual"), ("purchase_enabled", "Boleh dibeli")):
            result += v.select(
                label,
                "meta_" + field,
                [("1", "Ya"), ("0", "Tidak")],
                str(values.get("meta_" + field, "1" if metadata.get(field, True) else "0")),
            )
        result += "<p>Untuk dokumen baru. Dokumen dan jurnal lama tidak diubah; koreksi tetap memakai alur pembalik/retur.</p>"
    result += (
        '</div><div class="form-actions">'
        + v.link("/" + kind, "Batal", "button secondary")
        + '<button class="button primary" type="submit">Simpan master</button></div></form>'
    )
    if kind == "contacts":
        result += (
            "<p>Telepon, identitas legal, alamat penagihan/pengiriman dan rekening dikelola pada profil terstruktur. Metadata terdahulu dipertahankan tanpa disalin atau dihitung ulang otomatis.</p>"
            + v.link(
                "/master/contacts/" + record_id + "/profile", "Kelola profil terstruktur", "button secondary"
            )
        )
        legacy = [
            (key, metadata[key]) for key in ("phone", "tax_id", "shipping_address") if metadata.get(key)
        ]
        if legacy:
            result += (
                '<section class="panel"><h2>Metadata kontak terdahulu · baca saja</h2>'
                + v.table(["Field lama", "Nilai asli"], [[v.h(key), v.h(value)] for key, value in legacy])
                + "</section>"
            )
    if record["active"]:
        result += f'<details class="panel editor"><summary>Arsipkan master</summary><p>Histori dan relasi tetap tersimpan. Akun sistem/yang dipakai dan produk stok tidak dapat diarsipkan di sini.</p><form method="post" action="/master/{kind}/{v.h(record_id)}/archive">{v.hidden(csrf)}<input type="hidden" name="revision" value="{revision}"><button type="submit" class="button danger">Arsipkan</button></form></details>'
    return result


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> UIResult | None:
    own = (
        path == "/configuration"
        or path.startswith("/configuration/")
        or path == "/templates"
        or path.startswith("/templates/")
        or (
            path.startswith("/master/")
            and len(path.split("/")) == 5
            and path.split("/")[2] in cfg.MASTER_KINDS
        )
    )
    if not own:
        return None
    from . import business_policy_ui

    if policy_result := business_policy_ui.dispatch(conn, path, params, user, csrf, method, values):
        return policy_result
    result = UIResult()
    try:
        if method == "GET" and params.get("intent"):
            previous = conn.execute(
                "SELECT * FROM idempotency_keys WHERE key=? AND actor_id=?", (params["intent"], user["id"])
            ).fetchone()
            if (
                previous
                and previous["action"] in {"configuration.create", "configuration.update"}
                and path.startswith("/configuration/")
            ):
                previous_record = cfg.get_record(conn, previous["result_id"])
                return UIResult(
                    redirect="/configuration?" + urlencode({"kind": previous_record["kind"], "saved": "1"})
                )
            if (
                previous
                and previous["action"] == "template.update"
                and path == "/templates/" + previous["result_id"] + "/edit"
            ):
                return UIResult(redirect="/templates/" + previous["result_id"] + "/preview?saved=1")
            if previous and previous["action"] == "master.update" and path.startswith("/master/"):
                return UIResult(redirect="/" + path.split("/")[2] + "?saved=1")
        if path == "/configuration" and method == "GET":
            result.content = _configuration_list(conn, user, csrf, params)
        elif path == "/configuration/reminders" and method == "GET":
            result.title = "Pengingat lokal"
            result.content = (
                v.page_heading(
                    "PENGINGAT / PERUSAHAAN AKTIF",
                    "Pengingat lokal",
                    "Dihitung dari dokumen terbuka dan ulang tahun kontak. Tidak ada email/WhatsApp dikirim.",
                )
                + '<form class="report-filters" method="get">'
                + v.input_field(
                    "Tanggal pemeriksaan",
                    "date",
                    params.get("date", date.today().isoformat()),
                    "date",
                )
                + '<button class="button secondary" type="submit">Terapkan</button></form><section class="panel">'
                + _reminder_rows(conn, params.get("date"))
                + "</section>"
            )
        elif path == "/configuration/new":
            require_role(user, "admin")
            kind = str(values.get("kind") or params.get("kind") or "term")
            if kind not in cfg.KINDS:
                raise ac.ValidationError("Jenis pengaturan tidak ditemukan.")
            if method == "POST":
                data = {
                    "kind": kind,
                    "name": values.get("name", ""),
                    "code": values.get("code", ""),
                    "attributes": _attributes(kind, values),
                }
                cfg.create_record(conn, user, data, str(values.get("key", "")))
                return UIResult(redirect="/configuration?" + urlencode({"kind": kind, "saved": "1"}))
            if redirect := _require_intent(path, params):
                return redirect
            result.content = _config_form(conn, csrf, kind, params, values)
        elif path.startswith("/configuration/") and len(path.split("/")) == 4:
            require_role(user, "admin")
            _, _, record_id, action = path.split("/")
            record = cfg.get_record(conn, record_id)
            if action == "archive" and method == "POST":
                cfg.archive_record(
                    conn,
                    user,
                    {"id": record_id, "revision": values.get("revision", "")},
                    str(values.get("key", "")),
                )
                return UIResult(
                    redirect="/configuration?" + urlencode({"kind": record["kind"], "saved": "1"})
                )
            if action != "edit":
                return None
            if method == "POST":
                cfg.update_record(
                    conn,
                    user,
                    {
                        "id": record_id,
                        "revision": values.get("revision", ""),
                        "name": values.get("name", ""),
                        "attributes": _attributes(record["kind"], values),
                    },
                    str(values.get("key", "")),
                )
                return UIResult(
                    redirect="/configuration?" + urlencode({"kind": record["kind"], "saved": "1"})
                )
            if redirect := _require_intent(path, params):
                return redirect
            result.content = _config_form(conn, csrf, record["kind"], params, values, record)
        elif path == "/templates" and method == "GET":
            result.title, result.content = "Template dokumen", _template_list(conn, user, params)
        elif path.startswith("/templates/") and len(path.split("/")) == 4:
            _, _, template_id, action = path.split("/")
            template = cfg.get_template(conn, template_id)
            if action == "edit":
                require_role(user, "admin")
                if template["availability"] != "available":
                    raise ac.ValidationError("Kelayakan template ini belum tersedia.")
                if method == "POST":
                    cfg.edit_template(
                        conn,
                        user,
                        {
                            "id": template_id,
                            "revision": values.get("revision", ""),
                            "subject": values.get("subject", ""),
                            "body": values.get("body", ""),
                        },
                        str(values.get("key", "")),
                    )
                    return UIResult(redirect="/templates/" + template_id + "/preview?saved=1")
                if redirect := _require_intent(path, params):
                    return redirect
                result.content = _template_edit(conn, csrf, template, params, values)
            elif action == "preview" and method == "GET":
                result.content = _template_preview(conn, template_id, params)
            elif action == "download" and method == "GET":
                preview = cfg.preview_template(conn, template_id, params.get("document_id") or None)
                return UIResult(
                    body=(preview["subject"] + "\n\n" + preview["body"]).encode(),
                    content_type=preview["content_type"],
                    headers=[("Content-Disposition", 'attachment; filename="' + preview["filename"] + '"')],
                )
            else:
                return None
        elif path.startswith("/master/"):
            require_role(user)
            _, _, kind, record_id, action = path.split("/")
            record = cfg.get_master(conn, kind, record_id)
            if kind == "contacts" and action == "restore" and method == "POST":
                cfg.restore_contact(
                    conn,
                    user,
                    record_id,
                    {"revision": values.get("revision", "")},
                    str(values.get("key", "")),
                )
                return UIResult(redirect="/master/contacts/" + record_id)
            if action == "archive" and method == "POST":
                cfg.archive_master(
                    conn,
                    user,
                    kind,
                    record_id,
                    {"revision": values.get("revision", "")},
                    str(values.get("key", "")),
                )
                return UIResult(redirect="/" + kind + "?saved=1")
            if action != "edit":
                return None
            if not v.can_write(path):
                raise AccessDenied("Izin menulis master diperlukan untuk membuka form perubahan.")
            if method == "POST":
                metadata = {
                    **record["metadata"],
                    **{k.removeprefix("meta_"): val for k, val in values.items() if k.startswith("meta_")},
                }
                data = {
                    k: val
                    for k, val in values.items()
                    if k not in {"key", "csrf"} and not k.startswith("meta_")
                }
                if kind == "products" and "purchase_price" in data:
                    # The typed submitted field owns this value. Do not include
                    # the freshly read OLD price in the idempotency request;
                    # otherwise replaying the same form after save changes hash.
                    metadata.pop("purchase_price_minor", None)
                data["metadata"] = metadata
                cfg.update_master(conn, user, kind, record_id, data, str(values.get("key", "")))
                return UIResult(redirect="/" + kind + "?saved=1")
            if redirect := _require_intent(path, params):
                return redirect
            result.content = _master_form(conn, csrf, kind, record_id, params, values)
        else:
            return None
    except AccessDenied:
        raise
    except (ac.ValidationError, sqlite3.IntegrityError) as error:
        message = (
            str(error)
            if isinstance(error, ac.ValidationError)
            else "Kode sudah dipakai atau referensi tidak valid."
        )
        result.status = "422 Unprocessable Content"
        notice = '<div class="alert error" role="alert">' + v.h(message) + "</div>"
        try:
            if path == "/configuration/new":
                kind = str(values.get("kind") or params.get("kind") or "term")
                result.content = _config_form(conn, csrf, kind, params, values)
            elif path.startswith("/configuration/") and path.endswith("/edit"):
                record = cfg.get_record(conn, path.split("/")[2])
                result.content = _config_form(conn, csrf, record["kind"], params, values, record)
            elif path.startswith("/templates/") and path.endswith("/edit"):
                result.content = _template_edit(
                    conn, csrf, cfg.get_template(conn, path.split("/")[2]), params, values
                )
            elif path.startswith("/master/") and path.endswith("/edit"):
                result.content = _master_form(
                    conn, csrf, path.split("/")[2], path.split("/")[3], params, values
                )
            else:
                result.content = v.page_heading("VALIDASI", "Permintaan tidak disimpan", message)
        except (ac.ValidationError, KeyError, ValueError):
            result.content = v.page_heading("VALIDASI", "Periksa data Anda", message)
        result.content = notice + result.content
    return result
