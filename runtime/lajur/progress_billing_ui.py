"""Company-scoped fixed-fee contract forms and source-document traceability."""

from __future__ import annotations

import re
import sqlite3
from datetime import date, timedelta
from typing import Any

from . import accounting as ac
from . import (
    billing_documents,
    business_policy,
    configuration,
    history,
    progress_billing,
    progress_lines,
    trade,
)
from . import operations_ui as ui
from . import views as v
from .security import require_role

WARNING = "Tambahan Lajur · kontrak jasa fixed-fee. Rencana tidak memposting jurnal. DP adalah liabilitas; invoice progres/final mengakui pendapatan. Pajak dibulatkan kumulatif, final memakai sisa nilai bersih. Pengiriman barang/WIP dan pajak DP khusus belum dicakup kebijakan ini."
LABELS = {"dp": "Uang muka (DP)", "progress": "Progres", "final": "Final — sisa kontrak otomatis"}


def _new(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    fields = '<div class="form-grid">'
    fields += ui.entry("Tanggal kontrak", "date", data, date.today().isoformat(), "date")
    fields += ui.choose(
        "Pelanggan", "contact_id", ui.options(conn, "contacts", "WHERE kind=?", ("customer",)), data
    )
    products = [
        (row["id"], row["name"])
        for row in conn.execute(
            "SELECT p.id,p.name FROM products p WHERE NOT EXISTS (SELECT 1 FROM inventory_items i WHERE i.product_id=p.id) AND NOT EXISTS (SELECT 1 FROM inventory_bundle_versions b WHERE b.product_id=p.id) ORDER BY p.name,p.id"
        )
    ]
    try:
        count = int(data.get("rows", 1))
        if not 1 <= count <= 50:
            raise ValueError()
    except (TypeError, ValueError):
        raise ac.ValidationError("Jumlah rincian harus1–50.") from None
    tax_options = [
        (record["id"], record["name"] + " · " + str(record["attributes"]["rate"]) + "%")
        for record in configuration.list_records(conn, "tax")
        if record["attributes"]["scope"] in {"sale", "both"}
    ]
    fields += '<input type="hidden" name="rows" value="' + str(count) + '">'
    if count == 1:
        fields += ui.choose("Produk jasa / akun pendapatan", "product_id", products, data)
        fields += ui.entry(
            "Nilai bersih kontrak (sebelum pajak)",
            "amount",
            data,
            type_="number",
            extra='min="0.01" step="0.01"',
        )
        fields += ui.entry(
            "Tarif pajak (%)", "tax_rate", data, "0", "number", extra='min="0" max="100" step="0.01"'
        )
        fields += ui.choose(
            "Pajak konfigurasi (opsional, tarif manual isi0)", "tax_id", tax_options, data, required=False
        )
    else:
        lines = data.get("lines") or []
        for index in range(count):
            line = lines[index] if index < len(lines) else {}
            fields += '<fieldset class="panel editor"><legend>Rincian ' + str(index + 1) + "</legend>"
            fields += ui.choose(
                "Produk jasa rincian " + str(index + 1),
                "line_product_id",
                products,
                {"line_product_id": line.get("product_id", "")},
            )
            fields += ui.entry(
                "Nilai bersih rincian " + str(index + 1),
                "line_amount",
                {"line_amount": line.get("amount", "")},
                type_="number",
                extra='min="0.01" step="0.01"',
            )
            fields += ui.entry(
                "Pajak rincian " + str(index + 1) + " (%)",
                "line_tax_rate",
                {"line_tax_rate": line.get("tax_rate", "0")},
                type_="number",
                extra='min="0" max="100" step="0.01"',
            )
            fields += ui.choose(
                "Pajak konfigurasi rincian " + str(index + 1) + " (opsional)",
                "line_tax_id",
                tax_options,
                {"line_tax_id": line.get("tax_id", "")},
                required=False,
            )
            fields += "</fieldset>"
    fields += ui.entry("Nama / uraian kontrak", "description", data)
    result = ui.form(
        "Buat kontrak penagihan bertahap",
        WARNING,
        csrf,
        "/contracts/new",
        fields + "</div>",
        data,
        "/contracts",
        "Simpan kontrak tanpa jurnal",
        error,
    )
    result.content = (
        '<form class="report-filters" method="get" action="/contracts/new">'
        + ui.entry("Jumlah rincian jasa", "rows", {"rows": count}, type_="number", extra='min="1" max="50"')
        + '<button class="button secondary">Mulai form dengan jumlah rincian ini</button><p>Memulai form baru; simpan atau batalkan draf terlebih dahulu.</p></form>'
        + result.content
    )
    return result


def _detail(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> ui.UIResult:
    item = progress_billing.get_contract(conn, identity)
    actions = ui.action_link("/contracts/" + identity + "/stages/new", "+ Rencanakan tahap", actor)
    actions += v.link("/contracts/" + identity + "/print", "Cetak kontrak", "button secondary")
    actions += v.link("/contracts/" + identity + "/export.csv", "CSV kontrak", "button secondary")
    if actor["role"] == "owner" and ui.can_write("/contracts/" + identity + "/amend"):
        actions += v.link("/contracts/" + identity + "/amend", "Revisi plafon", "button secondary")
    if item["advance_available_minor"]:
        actions += ui.action_link("/contracts/" + identity + "/apply", "Terapkan DP ke invoice", actor)
        actions += ui.action_link("/contracts/" + identity + "/refund", "Kembalikan DP belum terpakai", actor)
    html = v.page_heading("PENAGIHAN BERTAHAP / TAMBAHAN LAJUR", item["number"], WARNING, actions)
    html += '<section class="panel editor"><h2>' + v.h(item["description"]) + "</h2><dl>"
    for label, value in [
        ("Pelanggan saat kontrak", item["snapshot"]["contact"]["name"]),
        ("Status", item["status"]),
        ("Versi plafon terakhir tercatat", str(item["revision"])),
        ("Nilai bersih awal", ac.amount_display(item["original_net_minor"])),
        ("Nilai bersih kontrak", ac.amount_display(item["net_minor"])),
        ("Nilai kontrak termasuk pajak", ac.amount_display(item["gross_minor"])),
        ("Sisa belum direncanakan", ac.amount_display(item["remaining_plan_minor"])),
        ("Pendapatan sudah diinvoiskan", ac.amount_display(item["earned_net_minor"])),
        ("Pajak sudah diinvoiskan", ac.amount_display(item["earned_tax_minor"])),
        ("DP belum diterapkan/dikembalikan", ac.amount_display(item["advance_available_minor"])),
    ]:
        html += "<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>"
    html += "</dl><p>Saldo invoice berikut mengikuti seluruh dokumen terposting. Jurnal sumber dan pembalik tetap tersedia pada masing-masing dokumen. Kontrak memakai kebijakan pendapatan saat invoice earned diterbitkan; ini bukan klaim algoritme sumber atau kepatuhan pajak DP khusus.</p></section>"
    html += ui.panel(
        "Rincian kontrak immutable",
        [
            "Jasa saat kontrak",
            "Plafon bersih",
            "Pajak saat kontrak",
            "Belum direncanakan",
            "Earned",
            "Pajak earned",
        ],
        [
            [
                v.h(line["snapshot"]["name"]),
                ac.amount_display(line["net_minor"]),
                progress_lines.tax_label(line),
                ac.amount_display(line["remaining_plan_minor"]),
                ac.amount_display(line["earned_minor"]),
                ac.amount_display(line["earned_tax_minor"]),
            ]
            for line in item["lines"]
        ],
    )
    rows, advances = [], []
    for stage in item["stages"]:
        source = stage["invoice"]
        links = v.link("/trade/" + source["id"], source["number"]) if source else "Belum ada invoice"
        choices = ""
        root = "/contract-stages/" + stage["id"]
        if not stage["void_date"]:
            if stage["kind"] == "dp" and stage["received_minor"] < stage["amount_minor"]:
                choices += ui.action_link(root + "/receive", "Terima DP", actor)
            elif stage["kind"] != "dp" and not source:
                choices += ui.action_link(root + "/issue", "Terbitkan invoice tahap", actor)
            choices += ui.action_link(root + "/cancel", "Batalkan tahap", actor)
        rows.append(
            [
                str(stage["sequence"]),
                v.h(LABELS[stage["kind"]]),
                v.h(stage["description"]),
                v.h(stage["due_date"]),
                ac.amount_display(stage["amount_minor"]),
                str(stage["contract_revision"]),
                v.h(stage["status"]),
                links,
                ac.amount_display(stage["open_minor"]) if source else "—",
                choices,
            ]
        )
        for advance in stage["advances"]:
            advances.append(
                [
                    v.h(stage["description"]),
                    v.link("/trade/" + advance["id"], advance["number"]),
                    v.h(advance["effective_date"]),
                    ac.amount_display(advance["total_minor"]),
                    ac.amount_display(advance["used_minor"]),
                    ac.amount_display(advance["refunded_minor"]),
                    ac.amount_display(advance["available_minor"]),
                    v.h(advance["status"]),
                ]
            )
    html += ui.panel(
        "Tahap kontrak — DP memakai nilai termasuk pajak; progres/final nilai bersih",
        [
            "Urut",
            "Jenis",
            "Tahap",
            "Jatuh tempo",
            "Rencana",
            "Versi plafon",
            "Status",
            "Invoice asal",
            "Sisa invoice",
            "Tindakan",
        ],
        rows,
    )
    html += ui.panel(
        "Penerimaan uang muka dan pemakaiannya",
        ["Tahap", "DP", "Tanggal", "Diterima", "Diterapkan", "Dikembalikan", "Tersedia", "Status"],
        advances,
    )
    html += ui.panel(
        "Riwayat perubahan plafon — nonposting",
        ["Versi", "Tanggal", "Alasan", "Bersih sebelum", "Bersih sesudah", "Gross sesudah"],
        [
            [
                str(event["revision"]),
                v.h(event["effective_date"]),
                v.h(event["reason"]),
                ac.amount_display(event["old_net_minor"]),
                ac.amount_display(event["new_net_minor"]),
                ac.amount_display(event["new_gross_minor"]),
            ]
            for event in item["amendments"]
        ],
    )
    html += "<p>Ringkasan memakai versi terakhir tercatat dan seluruh posting termasuk bertanggal masa depan. Laporan keuangan per tanggal tetap mengikuti ledger asli.</p>"
    html += v.link("/contracts", "Kembali ke semua kontrak", "button secondary")
    return ui.UIResult(item["number"], html, "Penagihan bertahap")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if path not in {"/contracts", "/contract-stages"} and not path.startswith(
        ("/contracts/", "/contract-stages/")
    ):
        return None
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    if path.endswith("/amend"):
        from .contract_amendments_ui import dispatch as amendment_dispatch

        return amendment_dispatch(conn, path, params, actor, csrf, method, values)
    if path == "/contracts/export.csv" and method == "GET":
        return billing_documents.export(conn, actor, "contracts", params)
    export_match = re.fullmatch(r"/contracts/([^/]+)/(print|export\.csv)", path)
    if export_match and method == "GET":
        identity, action = export_match.groups()
        return (
            billing_documents.print_contract(conn, identity)
            if action == "print"
            else billing_documents.export(conn, actor, "contracts", params, identity)
        )
    if path == "/contracts" and method == "GET":
        page = history.page_records(conn, "progress_contracts", params)
        html = v.page_heading(
            "TAMBAHAN LAJUR",
            "Penagihan bertahap",
            WARNING,
            ui.action_link("/contracts/new", "+ Buat kontrak", actor),
        )
        html += v.link("/goods-contracts", "Kontrak barang bertahap", "button secondary")
        html += v.link(
            ui.url("/contracts/export.csv", **params), "Ekspor semua hasil filter (CSV)", "button secondary"
        )
        html += history.filters(path, params)
        html += ui.panel(
            "Kontrak perusahaan aktif",
            ["Nomor", "Tanggal", "Kontrak", "Bersih awal", "Plafon kini", "Versi"],
            [
                [
                    v.link(path + "/" + row["id"], row["number"]),
                    v.h(row["effective_date"]),
                    v.h(row["description"]),
                    ac.amount_display(row["net_minor"]),
                    ac.amount_display(row["current_net_minor"]),
                    str(row["revision"]),
                ]
                for row in page.items
            ],
        )
        return ui.UIResult(
            "Penagihan bertahap", html + history.pager(path, params, page), "Penagihan bertahap"
        )
    if path == "/contracts/new":
        require_role(actor)
        if method == "GET":
            data, previous = ui._intent(conn, path, params, actor, "/contracts/{id}")
            return previous or _new(conn, csrf, data)
        entered = dict(values)
        try:
            count = int(values.get("rows", 1))
            if not 1 <= count <= 50:
                raise ac.ValidationError("Jumlah rincian harus1–50.")
            payload = {key: values.get(key) for key in ("date", "contact_id", "description")}
            if count > 1:
                columns = values.get("_columns", {})
                if any(
                    len(columns.get(name, [])) != count
                    for name in ["line_product_id", "line_amount", "line_tax_rate"]
                ):
                    raise ac.ValidationError("Jumlah kolom rincian kontrak tidak cocok.")
                if "line_tax_id" in columns and len(columns["line_tax_id"]) != count:
                    raise ac.ValidationError("Jumlah pilihan pajak rincian tidak cocok.")
                payload["lines"] = [
                    {
                        "product_id": columns["line_product_id"][i],
                        "amount": columns["line_amount"][i],
                        "tax_rate": columns["line_tax_rate"][i],
                        "tax_id": columns.get("line_tax_id", [""] * count)[i],
                    }
                    for i in range(count)
                ]
                entered["lines"] = payload["lines"]
            else:
                payload.update(
                    {key: values.get(key) for key in ("product_id", "amount", "tax_rate", "tax_id")}
                )
            identity = progress_billing.create_contract(conn, actor, payload, str(values.get("key", "")))
            return ui.UIResult(redirect="/contracts/" + identity)
        except (ac.ValidationError, ValueError) as exc:
            return _new(conn, csrf, entered, str(exc))
    match = re.fullmatch(r"/contracts/([^/]+)(?:/(stages/new|apply|refund))?", path)
    stage_match = re.fullmatch(r"/contract-stages/([^/]+)/(issue|receive|cancel)", path)
    if not match and not stage_match:
        raise LookupError()
    if match:
        identity, action = match.groups()
        if not action and method == "GET":
            return _detail(conn, actor, identity)
        item = progress_billing.get_contract(conn, identity)
        stage = None
    else:
        assert stage_match
        stage_id, action = stage_match.groups()
        item, stage = progress_billing._stage(conn, stage_id)
        identity = item["id"]
    require_role(actor)
    target = "/contracts/" + identity
    data, error = dict(values), ""
    if method == "GET":
        data, previous = ui._intent(conn, path, params, actor, target)
        if previous:
            return previous
    elif method == "POST":
        try:
            key = str(values.get("key", ""))
            if action == "stages/new":
                stage_data = {
                    field: values.get(field) for field in ("kind", "amount", "due_date", "description")
                }
                allocation = [
                    {"line_id": line["id"], "amount": values["alloc_" + line["id"]]}
                    for line in item["lines"]
                    if values.get("alloc_" + line["id"], "") != ""
                ]
                if allocation:
                    stage_data["lines"] = allocation
                progress_billing.add_stage(
                    conn,
                    actor,
                    identity,
                    stage_data,
                    key,
                )
            elif action == "issue" and stage:
                metadata = ui._editor_metadata(values)
                progress_billing.issue_stage(
                    conn,
                    actor,
                    stage["id"],
                    {
                        field: metadata.get(field)
                        for field in ("date", "reference", "sales_person", "tag_ids", "custom_fields")
                    },
                    key,
                )
            elif action == "receive" and stage:
                receipt = {field: values.get(field) for field in ("date", "amount")}
                if "bank_account_id" in values:
                    receipt["bank_account_id"] = values["bank_account_id"]
                progress_billing.receive_dp(conn, actor, stage["id"], receipt, key)
            elif action == "cancel" and stage:
                progress_billing.void_stage(
                    conn, actor, stage["id"], {field: values.get(field) for field in ("date", "reason")}, key
                )
            elif action in {"apply", "refund"}:
                allowed_advances = {a["id"] for s in item["stages"] for a in s["advances"]}
                allowed_invoices = {s["invoice"]["id"] for s in item["stages"] if s["invoice"]}
                if values.get("advance_id") not in allowed_advances or (
                    action == "apply" and values.get("invoice_id") not in allowed_invoices
                ):
                    raise ac.ValidationError("DP dan invoice harus berasal dari kontrak ini.")
                operation_fields = (
                    ("advance_id", "invoice_id", "date", "amount")
                    if action == "apply"
                    else ("advance_id", "date", "amount", "reason")
                )
                operation = trade.apply_advance if action == "apply" else trade.refund_advance
                payload = {field: values.get(field) for field in operation_fields}
                if action == "refund" and "bank_account_id" in values:
                    payload["bank_account_id"] = values["bank_account_id"]
                operation(conn, actor, payload, key)
            else:
                raise LookupError()
            return ui.UIResult(redirect=target)
        except ac.ValidationError as exc:
            error = str(exc)
    fields = "<p>" + v.h(WARNING) + '</p><div class="form-grid">'
    titles = {
        "stages/new": "Rencanakan tahap",
        "issue": "Terbitkan invoice tahap",
        "receive": "Terima uang muka",
        "cancel": "Batalkan tahap",
        "apply": "Terapkan DP ke invoice kontrak",
        "refund": "Refund DP belum terpakai",
    }
    if action == "stages/new":
        fields += ui.choose("Jenis tahap", "kind", list(LABELS.items()), data, "progress")
        fields += ui.entry(
            "Nilai tahap (diabaikan untuk final)",
            "amount",
            data,
            progress_billing._decimal(item["remaining_plan_minor"]),
            "number",
            required=False,
            extra='min="0.01" step="0.01"',
        )
        fields += ui.entry(
            "Jatuh tempo tahap", "due_date", data, (date.today() + timedelta(days=30)).isoformat(), "date"
        )
        fields += ui.entry("Nama tahap", "description", data)
        if len(item["lines"]) > 1:
            fields += '</div><fieldset class="panel editor"><legend>Alokasi rincian progres (opsional)</legend><p>Kosongkan semuanya untuk mengisi plafon sesuai urutan rincian. Jika diisi, jumlah harus sama dengan nilai progres. DP dan final harus kosong; final selalu seluruh sisa rincian.</p><div class="form-grid">'
            for line in item["lines"]:
                fields += ui.entry(
                    line["snapshot"]["name"] + " · sisa " + ac.amount_display(line["remaining_plan_minor"]),
                    "alloc_" + line["id"],
                    data,
                    type_="number",
                    required=False,
                    extra='min="0.01" step="0.01"',
                )
            fields += '</div></fieldset><div class="form-grid">'
        fields += "<p>DP dinyatakan dalam nominal penerimaan. Progres dinyatakan dalam nilai bersih sebelum pajak. Final otomatis memakai sisa nilai bersih yang belum direncanakan.</p>"
    else:
        fields += ui.entry(
            "Tanggal", "date", data, max(date.today().isoformat(), item["effective_date"]), "date"
        )
        if action in {"apply", "refund"}:
            advances = [
                (a["id"], a["number"] + " · tersedia " + ac.amount_display(a["available_minor"]))
                for s in item["stages"]
                for a in s["advances"]
                if a["available_minor"] > 0
            ]
            fields += ui.choose("DP kontrak", "advance_id", advances, data)
            if action == "apply":
                invoices = [
                    (
                        s["invoice"]["id"],
                        s["invoice"]["number"] + " · sisa " + ac.amount_display(s["open_minor"]),
                    )
                    for s in item["stages"]
                    if s["invoice"] and s["open_minor"] > 0 and s["invoice"]["status"] == "posted"
                ]
                fields += ui.choose("Invoice kontrak", "invoice_id", invoices, data)
        if action in {"receive", "apply", "refund"}:
            fields += ui.entry(
                "Nominal",
                "amount",
                data,
                progress_billing._decimal(stage["amount_minor"] - stage["received_minor"])
                if stage and action == "receive"
                else "",
                "number",
                extra='min="0.01" step="0.01"',
            )
        if action in {"cancel", "refund"}:
            fields += ui.entry("Alasan", "reason", data)
        if action in {"receive", "refund"}:
            fields += ui.choose(
                "Rekening kas / bank",
                "bank_account_id",
                ui._bank_options(conn),
                data,
                ac.system_account(conn, "bank"),
            )
        if action == "issue":
            rules = business_policy.settings(conn, "sale")["values"]
            fields += ui._trade_policy_inputs(conn, "sale", "invoice", data, rules, include_terms=False)
            fields += "<p>Jatuh tempo mengikuti tahap immutable. Tag, custom field, referensi dan sales divalidasi menurut aturan perusahaan sebelum approval/posting; field wajib tidak dilewati.</p>"
    return ui.form(
        titles[str(action)],
        item["number"],
        csrf,
        path,
        fields + "</div>",
        data,
        target,
        titles[str(action)],
        error,
        focus_error=action == "stages/new",
        form_class="panel editor stage-editor" if action == "stages/new" else "panel editor",
    )
