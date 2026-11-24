"""Server-rendered operational workspaces; no external integrations or source access."""

from __future__ import annotations

import csv
import importlib
import io
import json
import re
import secrets
import sqlite3
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import history
from . import views as v
from .asset_action_status import depreciation_unavailable_reason
from .db import transaction
from .product_profiles import default_purchase_minor
from .security import require_role
from .ui_permissions import can_write


@dataclass
class UIResult:
    title: str = ""
    content: str = ""
    current: str = ""
    redirect: str | None = None
    status: str = "200 OK"
    body: bytes | None = None
    content_type: str | None = None
    headers: list[tuple[str, str]] = field(default_factory=list)
    stream: Iterable[bytes] | None = None


def module(name: str) -> Any:
    return importlib.import_module("lajur." + name)


def dec(value: int, scale: int = 100) -> str:
    sign = "-" if value < 0 else ""
    major, minor = divmod(abs(value), scale)
    width = len(str(scale)) - 1
    return f"{sign}{major}.{minor:0{width}}"


def quantity(value: int) -> str:
    return dec(value, 1000).rstrip("0").rstrip(".")


def url(path: str, **params: Any) -> str:
    return path + (
        "?" + urlencode({key: value for key, value in params.items() if value is not None}) if params else ""
    )


def options(
    conn: sqlite3.Connection, kind: str, where: str = "", values: tuple[Any, ...] = ()
) -> list[tuple[str, str]]:
    queries = {
        ("products", ""): "SELECT id,sku code,name FROM products ORDER BY name",
        (
            "products",
            "WHERE id NOT IN (SELECT product_id FROM inventory_items)",
        ): "SELECT id,sku code,name FROM products WHERE id NOT IN (SELECT product_id FROM inventory_items) ORDER BY name",
        (
            "products",
            "WHERE id IN (SELECT product_id FROM inventory_items)",
        ): "SELECT id,sku code,name FROM products WHERE id IN (SELECT product_id FROM inventory_items) ORDER BY name",
        ("contacts", ""): "SELECT id,code,name FROM contacts ORDER BY name",
        ("contacts", "WHERE kind=?"): "SELECT id,code,name FROM contacts WHERE kind=? ORDER BY name",
        ("warehouses", ""): "SELECT id,code,name FROM inventory_warehouses WHERE active=1 ORDER BY name",
    }
    query = queries.get((kind, where))
    if not query:
        raise ValueError("Unsupported option source")
    rows = conn.execute(query, values)
    return [
        (str(row["id"]), f"{row['code']} · {row['name']}")
        for row in rows
        if kind == "warehouses" or module("configuration").master_is_active(conn, kind, row["id"])
    ]


def choose(
    label: str,
    name: str,
    choices: list[tuple[str, str]],
    data: dict[str, Any],
    default: str = "",
    required: bool = True,
) -> str:
    result = v.select(label, name, choices, str(data.get(name, default) or ""))
    return result if required else result.replace(" required>", ">")


def entry(
    label: str,
    name: str,
    data: dict[str, Any],
    default: Any = "",
    type_: str = "text",
    required: bool = True,
    extra: str = "",
) -> str:
    if type_ == "number" and not extra:
        extra = 'step="0.01"'
    return v.input_field(label, name, data.get(name, default) or "", type_, extra, required)


def area(label: str, name: str, data: dict[str, Any], default: str = "", required: bool = True) -> str:
    return f'<label>{v.h(label)}<textarea name="{v.h(name)}" rows="12" {"required" if required else ""}>{v.h(data.get(name, default))}</textarea></label>'


def notice(
    error: str = "", *, focus_error: bool = False, focus_kind: str = "approval", error_id: str = ""
) -> str:
    if not error:
        return ""
    focus = ""
    classes = "alert error"
    if focus_error:
        if focus_kind == "payment":
            focus = ' data-payment-error tabindex="-1" autofocus'
        elif focus_kind == "combined":
            focus = ' data-combined-error tabindex="-1" autofocus'
        elif focus_kind == "stage":
            focus = ' data-stage-error tabindex="-1" autofocus'
        elif focus_kind == "budget":
            focus = ' data-budget-error tabindex="-1" autofocus'
        elif focus_kind == "trade":
            focus = ' tabindex="-1" autofocus'
            classes += " trade-error"
        else:
            focus = ' tabindex="-1" autofocus data-approval-error'
    identity = f' id="{v.h(error_id)}"' if error_id else ""
    return f'<div class="{classes}" role="alert"{focus}{identity}>{v.h(error)}</div>'


def form(
    title: str,
    subtitle: str,
    csrf: str,
    action: str,
    content: str,
    data: dict[str, Any],
    cancel: str,
    submit: str = "Simpan",
    error: str = "",
    multipart: bool = False,
    focus_error: bool = False,
    form_class: str = "panel editor",
) -> UIResult:
    payment = focus_error and (
        action in {"/trade/payment", "/trade/advance"} or action.endswith(("/payment", "/apply"))
    )
    approval = "approval-editor" in form_class.split()
    budget = "budget-editor" in form_class.split()
    stage = "stage-editor" in form_class.split()
    advance_error = bool(error) and focus_error and action == "/trade/advance"
    stage_error = bool(error) and focus_error and stage
    kind = (
        "approval"
        if approval
        else ("budget" if budget else ("stage" if stage else ("payment" if payment else "trade")))
    )
    html = v.page_heading("RUANG OPERASIONAL", title, subtitle) + notice(
        error,
        focus_error=focus_error,
        focus_kind=kind,
        error_id="advance-form-error" if advance_error else "stage-form-error" if stage_error else "",
    )
    encoding = 'enctype="multipart/form-data"' if multipart else ""
    editor_class = (
        form_class
        if approval or budget or stage or not focus_error
        else ("panel editor payment-editor" if payment else "panel editor trade-editor")
    )
    semantics = (
        ' aria-label="Uang muka" aria-describedby="advance-form-error"'
        if advance_error
        else ' aria-label="Rencanakan tahap" aria-describedby="stage-form-error"'
        if stage_error
        else ""
    )
    html += f'<form class="{v.h(editor_class)}" method="post" action="{v.h(action)}" {encoding}{semantics}>'

    editable = can_write(action, data)
    if not editable:
        html += '<p class="alert" role="status">Peran perusahaan Anda hanya dapat membaca formulir ini.</p><fieldset disabled>'
    html += v.hidden(csrf, str(data.get("key") or secrets.token_urlsafe(24))) + content
    if not editable:
        html += "</fieldset>"
    html += (
        '<div class="form-actions">'
        + v.link(cancel, "Batal", "button secondary")
        + (f'<button class="button primary" type="submit">{v.h(submit)}</button>' if editable else "")
        + "</div></form>"
    )
    return UIResult(title, html, status="422 Unprocessable Content" if error else "200 OK")


def action_link(path: str, label: str, actor: sqlite3.Row) -> str:
    return v.link(path, label, "button secondary") if actor["role"] != "viewer" and can_write(path) else ""


def panel(title: str, headings: list[str], rows: list[list[str]], action: str = "") -> str:
    return (
        '<section class="panel"><div class="panel-heading"><h2>'
        + v.h(title)
        + "</h2>"
        + action
        + "</div>"
        + v.table(headings, rows)
        + "</section>"
    )


def mapping_fields(
    conn: sqlite3.Connection, data: dict[str, Any], specifications: list[tuple[str, str, str | None, bool]]
) -> str:
    return "".join(
        choose(label, name, v.account_options(conn, kind), data, required=required)
        for label, name, kind, required in specifications
    )


def _intent(
    conn: sqlite3.Connection, path: str, params: dict[str, str], user: sqlite3.Row, destination: str
) -> tuple[dict[str, Any], UIResult | None]:
    require_role(user)
    key = params.get("intent", "")
    if not key:
        return {}, UIResult(redirect=url(path, **{**params, "intent": secrets.token_urlsafe(24)}))
    if not re.fullmatch(r"[a-zA-Z0-9_-]{16,100}", key):
        raise ac.ValidationError("Identitas form tidak valid. Mulai kembali dari navigasi.")
    previous = conn.execute(
        "SELECT result_id FROM idempotency_keys WHERE key=? AND actor_id=?", (key, user["id"])
    ).fetchone()
    if previous:
        return {}, UIResult(redirect=destination.replace("{id}", str(previous["result_id"])))
    return {"key": key, **{key: value for key, value in params.items() if key != "intent"}}, None


def _clean(values: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in values.items() if key not in {"csrf", "key", "_columns", "_files"}}


def _inventory_page(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> UIResult:
    inventory = module("inventory")
    rows = inventory.stock_summary(conn)
    output = []
    for raw in rows:
        row = dict(raw)
        product_id = row.get("product_id", row.get("id"))
        output.append(
            [
                v.link(
                    "/inventory/" + str(product_id),
                    str(row.get("sku", "")) + " · " + str(row.get("name", row.get("product_name", ""))),
                ),
                v.h(row.get("warehouse") or "Belum ada stok"),
                quantity(int(row.get("quantity_milli", 0))),
                ac.amount_display(int(row.get("value_minor", 0))),
                v.badge(
                    "Periksa stok"
                    if int(row.get("quantity_milli", 0)) <= int(row.get("minimum_quantity_milli", 0))
                    else "Tersedia",
                    "amber"
                    if int(row.get("quantity_milli", 0)) <= int(row.get("minimum_quantity_milli", 0))
                    else "mint",
                ),
            ]
        )
    actions = (
        action_link("/inventory/new", "+ Lacak produk", actor)
        + action_link("/inventory/adjust", "Penyesuaian stok", actor)
        + action_link("/inventory/transfer", "Transfer gudang", actor)
    )
    workflow_links = (
        v.link("/inventory/boms", "Formula produksi", "button secondary")
        + v.link("/inventory/plans", "Rencana produksi", "button secondary")
        + v.link("/inventory/conversions", "Konversi produk", "button secondary")
        + action_link("/inventory/transfer-batch", "Transfer gabungan", actor)
    )
    workflow_links += v.link("/inventory/materials", "Material", "button secondary") + v.link(
        "/inventory/bundles", "Produk paket", "button secondary"
    )
    workflow_links += v.link(
        "/inventory/adjustment-batches", "Penyesuaian beberapa produk", "button secondary"
    )
    workflow_links += v.link("/inventory/counts", "Perhitungan stok fisik", "button secondary")
    workflow_links += v.link("/inventory/adjustments", "Penyesuaian & metadata", "button secondary")
    workflow_links += v.link("/inventory/corrections", "Koreksi & histori stok", "button secondary")
    html = v.page_heading(
        "INVENTORI / AVERAGING",
        "Persediaan yang terlacak",
        "Jumlah dan nilai bergerak bersama; setiap mutasi dapat ditelusuri ke dokumen dan jurnalnya.",
        actions,
    )
    html += '<div class="tabs">' + workflow_links + "</div>"
    html += '<div class="alert info">Averaging per produk dan gudang · FIFO OFF/terkunci. Mutasi mundur melewati histori terakhir ditolak sampai restatement tersedia; algoritme sumber belum diklaim setara.</div>'
    html += panel("Stok & nilai", ["Produk", "Gudang", "Kuantitas", "Nilai", "Kondisi"], output)
    warehouses = conn.execute("SELECT * FROM inventory_warehouses ORDER BY code").fetchall()
    html += panel(
        "Gudang",
        ["Kode", "Nama", "Alamat"],
        [
            [v.h(x["code"]), v.link("/warehouses/" + x["id"], x["name"]), v.h(x["address"])]
            for x in warehouses
        ],
        action_link("/warehouses/new", "+ Tambah gudang", actor),
    )
    return UIResult("Inventori", html, "Inventori")


def _inventory_detail(conn: sqlite3.Connection, actor: sqlite3.Row, product_id: str) -> UIResult:
    product = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    if not product or not module("inventory").is_stock(conn, product_id):
        raise LookupError()
    html = v.page_heading(
        "INVENTORI / PRODUK",
        product["name"],
        product["sku"],
        v.link("/inventory", "← Inventori", "button secondary"),
    )
    html += (
        '<div class="tabs">'
        + action_link("/inventory/" + product_id + "/edit", "Atur stok minimum & mapping", actor)
        + action_link("/inventory/" + product_id + "/units", "Tambah konversi satuan", actor)
        + "</div>"
    )
    balances = conn.execute(
        "SELECT b.*,w.name warehouse FROM inventory_balances b JOIN inventory_warehouses w ON w.id=b.warehouse_id WHERE b.product_id=? ORDER BY w.name",
        (product_id,),
    ).fetchall()
    html += panel(
        "Posisi per gudang",
        ["Gudang", "Kuantitas", "Nilai", "Mutasi terakhir"],
        [
            [
                v.h(x["warehouse"]),
                quantity(x["quantity_milli"]),
                ac.amount_display(x["value_minor"]),
                v.h(x["last_effective_date"] or "—"),
            ]
            for x in balances
        ],
    )
    movements = module("inventory").movements(conn, product_id=product_id)
    rows = []
    for raw in movements:
        row = dict(raw)
        target = (
            "/inventory/operations/" + str(row["operation_id"])
            if row.get("operation_id")
            else "/documents/" + str(row.get("document_id", ""))
        )
        rows.append(
            [
                v.h(row["effective_date"]),
                v.h(row.get("warehouse", row.get("warehouse_id", ""))),
                v.h(row["direction"]),
                quantity(row["quantity_milli"]),
                ac.amount_display(row["value_minor"]),
                quantity(row["quantity_after_milli"]),
                ac.amount_display(row["value_after_minor"]),
                v.link(target, "Telusuri →"),
            ]
        )
    html += panel(
        "Kartu stok",
        ["Tanggal", "Gudang", "Arah", "Jumlah", "Nilai mutasi", "Saldo qty", "Saldo nilai", "Sumber"],
        rows,
    )
    units = conn.execute(
        "SELECT * FROM inventory_unit_conversions WHERE product_id=? ORDER BY unit_name", (product_id,)
    ).fetchall()
    html += panel(
        "Konversi satuan",
        ["Satuan", "Faktor terhadap satuan dasar"],
        [[v.h(x["unit_name"]), v.h(str(x["numerator"]) + "/" + str(x["denominator"]))] for x in units],
    )
    return UIResult("Kartu stok", html, "Inventori")


def _inventory_form(
    conn: sqlite3.Connection, csrf: str, action: str, data: dict[str, Any], error: str = ""
) -> UIResult:
    today = date.today().isoformat()
    fields = '<div class="form-grid">'
    if action == "/warehouses/new":
        title = "Tambah gudang"
        fields += (
            entry("Kode gudang", "code", data)
            + entry("Nama gudang", "name", data)
            + entry("Alamat (opsional)", "address", data, required=False)
            + area("Deskripsi gudang (opsional)", "description", data, required=False).replace(
                'rows="12"', 'rows="4" maxlength="2000"'
            )
        )
        submit, cancel = "Simpan gudang", "/inventory"
    elif action.startswith("/warehouses/"):
        title = "Tambah rak"
        fields += (
            entry("Kode rak", "code", data)
            + entry("Nama rak", "name", data)
            + area("Keterangan (opsional)", "description", data, required=False).replace(
                'rows="12"', 'rows="4" maxlength="2000"'
            )
        )
        submit, cancel = "Simpan rak", action.rsplit("/", 1)[0]
    elif action == "/inventory/new":
        title = "Lacak inventori produk"
        fields += choose(
            "Produk",
            "product_id",
            options(conn, "products", "WHERE id NOT IN (SELECT product_id FROM inventory_items)"),
            data,
        )
        fields += entry("Stok minimum", "minimum_quantity", data, "0", "number", extra='min="0" step="0.001"')
        fields += mapping_fields(
            conn,
            data,
            [
                ("Akun persediaan (opsional)", "inventory_account_id", "asset", False),
                ("Akun HPP (opsional)", "cogs_account_id", "expense", False),
            ],
        )
        submit, cancel = "Aktifkan pelacakan", "/inventory"
    elif action == "/inventory/adjust":
        title = "Penyesuaian stok"
        fields += choose(
            "Produk",
            "product_id",
            options(conn, "products", "WHERE id IN (SELECT product_id FROM inventory_items)"),
            data,
        )
        fields += choose("Gudang", "warehouse_id", options(conn, "warehouses"), data)
        fields += choose(
            "Arah penyesuaian", "direction", [("in", "Tambah stok"), ("out", "Kurangi stok")], data, "in"
        )
        fields += entry("Tanggal", "date", data, today, "date") + entry(
            "Kuantitas", "quantity", data, "", "number", extra='min="0.001" step="0.001"'
        )
        fields += entry(
            "Total nilai tambahan (IDR, hanya tambah stok)", "value", data, "", "number", required=False
        )
        fields += choose(
            "Akun selisih (opsional)", "offset_account_id", v.account_options(conn), data, required=False
        )
        fields += entry("Keterangan", "description", data)
        fields += module("inventory_metadata_ui").fields(conn, data)
        submit, cancel = "Posting penyesuaian", "/inventory"
    elif action == "/inventory/transfer":
        title = "Transfer antar gudang"
        fields += choose(
            "Produk",
            "product_id",
            options(conn, "products", "WHERE id IN (SELECT product_id FROM inventory_items)"),
            data,
        )
        fields += choose("Gudang asal", "from_warehouse_id", options(conn, "warehouses"), data) + choose(
            "Gudang tujuan", "to_warehouse_id", options(conn, "warehouses"), data
        )
        fields += (
            entry("Tanggal", "date", data, today, "date")
            + entry("Kuantitas", "quantity", data, "", "number", extra='min="0.001" step="0.001"')
            + entry("Keterangan", "description", data)
        )
        submit, cancel = "Simpan transfer", "/inventory"
    else:
        title = "Balikkan mutasi inventori"
        fields += entry("Tanggal pembalik", "date", data, today, "date") + entry("Alasan", "reason", data)
        submit, cancel = "Posting pembalik", action.rsplit("/", 1)[0]
    return form(
        title,
        "Mutasi disimpan atomik dengan nilai dan jejak audit. Saldo negatif dan periode terkunci ditolak.",
        csrf,
        action,
        fields + "</div>",
        data,
        cancel,
        submit,
        error,
    )


def _warehouse_detail(conn: sqlite3.Connection, actor: sqlite3.Row, warehouse_id: str) -> UIResult:
    warehouse = conn.execute("SELECT * FROM inventory_warehouses WHERE id=?", (warehouse_id,)).fetchone()
    if not warehouse:
        raise LookupError()
    html = v.page_heading(
        "GUDANG",
        warehouse["name"],
        warehouse["address"],
        v.link("/inventory", "← Inventori", "button secondary"),
    )
    description = module("inventory").warehouse_description(conn, warehouse_id)
    html += (
        '<section class="panel"><h2>Deskripsi gudang</h2><p>'
        + v.h(description or "Belum diisi").replace("\n", "<br>")
        + "</p></section>"
    )
    html += action_link("/warehouses/" + warehouse_id + "/edit", "Ubah gudang", actor)
    rows = conn.execute(
        "SELECT b.*,p.name,p.sku FROM inventory_balances b JOIN products p ON p.id=b.product_id WHERE warehouse_id=? ORDER BY p.name",
        (warehouse_id,),
    ).fetchall()
    html += panel(
        "Stok gudang",
        ["Produk", "Kuantitas", "Nilai"],
        [
            [
                v.link("/inventory/" + x["product_id"], x["sku"] + " · " + x["name"]),
                quantity(x["quantity_milli"]),
                ac.amount_display(x["value_minor"]),
            ]
            for x in rows
        ],
    )
    racks = conn.execute(
        "SELECT * FROM inventory_racks WHERE warehouse_id=? ORDER BY code", (warehouse_id,)
    ).fetchall()
    html += panel(
        "Rak",
        ["Kode", "Nama"],
        [[v.link("/master/racks/" + x["id"], x["code"]), v.h(x["name"])] for x in racks],
        action_link("/warehouses/" + warehouse_id + "/racks", "+ Tambah rak", actor),
    )
    return UIResult("Detail gudang", html, "Inventori")


def _production_page(
    conn: sqlite3.Connection, actor: sqlite3.Row, path: str, params: dict[str, str] | None = None
) -> UIResult:
    params = params or {}
    extra, pagination_html = "", ""
    if path == "/inventory/boms":
        title, action = "Formula produksi", action_link("/inventory/boms/new", "+ Formula baru", actor)
        records = conn.execute(
            "SELECT b.*,p.name product,p.sku FROM inventory_boms b JOIN products p ON p.id=b.output_product_id ORDER BY b.created_at DESC"
        ).fetchall()
        rows = [
            [
                v.link("/inventory/boms/" + x["id"], x["name"]),
                v.h(x["sku"] + " · " + x["product"]),
                quantity(x["output_quantity_milli"]),
                v.h(x["created_at"]),
            ]
            for x in records
        ]
        headings = ["Formula", "Produk hasil", "Jumlah dasar", "Dibuat UTC"]
    elif path == "/inventory/plans":
        title, action = "Rencana produksi", action_link("/inventory/plans/new", "+ Rencana baru", actor)
        if actor["role"] == "owner":
            action += v.link("/inventory/plans/priority", "Atur prioritas", "button secondary")
        from . import production_priority

        page = production_priority.page(conn, params)
        records = page.items
        current = production_priority.policy(conn)
        extra = (
            '<p class="alert info">Prioritas kebutuhan: '
            + v.h(production_priority.MODES[current["mode"]])
            + " · revisi "
            + str(current["revision"])
            + ". Posisi antrean tetap saat difilter; rencana selesai berada sesudah rencana aktif. Bahan hanya dibandingkan antar rencana di gudang sama; bukan hard reservation.</p>"
        )
        extra += history.filters(
            path,
            params,
            choose(
                "Status rencana",
                "status",
                [("", "Semua status"), ("active", "Direncanakan"), ("completed", "Selesai")],
                params,
                required=False,
            )
            + choose(
                "Gudang",
                "warehouse_id",
                [
                    (row["id"], row["code"] + " · " + row["name"])
                    for row in conn.execute("SELECT id,code,name FROM inventory_warehouses ORDER BY code,id")
                ],
                params,
                required=False,
            ),
        )
        extra += v.link(
            url("/inventory/plans/export.csv", **params), "Ekspor seluruh hasil CSV", "button secondary"
        )
        pagination_html = history.pager(path, params, page)
        rows = [
            [
                v.h(x["priority_position"] or "—"),
                v.link("/inventory/plans/" + x["id"], x["name"]),
                v.h(x["formula"]),
                v.h(x["warehouse"]),
                v.h(x["target_date"]),
                quantity(x["quantity_milli"]),
                v.badge(
                    "Selesai" if x["operation_id"] else "Direncanakan",
                    "mint" if x["operation_id"] else "amber",
                ),
            ]
            for x in records
        ]
        headings = ["Prioritas aktif", "Rencana", "Formula", "Gudang", "Target", "Jumlah", "Status"]
    else:
        title, action = "Konversi produk", action_link("/inventory/conversion", "+ Konversi baru", actor)
        records = conn.execute(
            "SELECT * FROM inventory_operations WHERE kind='conversion' AND state='posted' ORDER BY effective_date DESC,created_at DESC"
        ).fetchall()
        rows = [
            [
                v.link("/inventory/operations/" + x["id"], x["description"]),
                v.h(x["effective_date"]),
                v.h(x["created_at"]),
            ]
            for x in records
        ]
        headings = ["Konversi", "Tanggal", "Dibuat UTC"]
    html = v.page_heading(
        "INVENTORI / PRODUKSI",
        title,
        "Formula berversi dan rencana tidak memposting stok sampai produksi dilaksanakan. Nilai bahan dan hasil tetap dapat ditelusuri.",
        action,
    )
    html += (
        '<div class="tabs">'
        + v.link("/inventory", "Stok")
        + v.link("/inventory/boms", "Formula")
        + v.link("/inventory/plans", "Rencana")
        + v.link("/inventory/conversions", "Konversi")
        + "</div>"
    )
    html += extra + panel(title, headings, rows) + pagination_html
    return UIResult(title, html, "Inventori")


def _production_detail(conn: sqlite3.Connection, actor: sqlite3.Row, kind: str, record_id: str) -> UIResult:
    if kind == "boms":
        item = conn.execute(
            "SELECT b.*,p.name product,p.sku FROM inventory_boms b JOIN products p ON p.id=b.output_product_id WHERE b.id=?",
            (record_id,),
        ).fetchone()
        if not item:
            raise LookupError()
        actions = action_link(
            url("/inventory/manufacture", bom_id=record_id), "Produksi sekarang", actor
        ) + action_link(url("/inventory/plans/new", bom_id=record_id), "Rencanakan produksi", actor)
        html = v.page_heading(
            "PRODUKSI / FORMULA",
            item["name"],
            quantity(item["output_quantity_milli"]) + " × " + item["product"],
            actions,
        )
        rows = conn.execute(
            "SELECT l.*,p.name,p.sku FROM inventory_bom_lines l JOIN products p ON p.id=l.product_id WHERE l.bom_id=? ORDER BY p.name",
            (record_id,),
        ).fetchall()
        html += panel(
            "Komposisi bahan",
            ["Produk", "Kuantitas dasar"],
            [
                [
                    v.link("/inventory/" + x["product_id"], x["sku"] + " · " + x["name"]),
                    quantity(x["quantity_milli"]),
                ]
                for x in rows
            ],
        )
    else:
        item = conn.execute(
            "SELECT p.*,b.name formula,w.name warehouse FROM inventory_production_plans p JOIN inventory_boms b ON b.id=p.bom_id JOIN inventory_warehouses w ON w.id=p.warehouse_id WHERE p.id=?",
            (record_id,),
        ).fetchone()
        if not item:
            raise LookupError()
        action = (
            v.link(
                "/inventory/operations/" + item["operation_id"], "Buka hasil produksi →", "button secondary"
            )
            if item["operation_id"]
            else action_link("/inventory/plans/" + record_id + "/execute", "Laksanakan produksi", actor)
        )
        html = v.page_heading(
            "PRODUKSI / RENCANA", item["name"], item["formula"] + " · " + item["warehouse"], action
        )
        html += (
            '<section class="panel editor"><dl><dt>Tanggal rencana</dt><dd>'
            + v.h(item["planned_date"])
            + "</dd><dt>Target</dt><dd>"
            + v.h(item["target_date"])
            + "</dd><dt>Kuantitas hasil</dt><dd>"
            + quantity(item["quantity_milli"])
            + "</dd><dt>Status</dt><dd>"
            + ("Selesai" if item["operation_id"] else "Direncanakan")
            + "</dd><dt>Catatan</dt><dd>"
            + v.h(item["note"])
            + "</dd></dl></section>"
        )
        material = module("inventory").production_material_status(conn, record_id)
        html += (
            '<p class="alert info" role="note">'
            + v.h(material["note"])
            + (" Snapshot beku saat realisasi." if material["frozen"] else "")
            + "</p>"
        )
        html += panel(
            "Kecukupan bahan baku",
            [
                "Produk",
                "Kebutuhan",
                "Stok",
                "Kebutuhan rencana didahulukan",
                "Tersedia menurut prioritas",
                "Kekurangan",
            ],
            [
                [
                    v.h(row["product_name"]),
                    *[
                        quantity(row[field])
                        for field in (
                            "need_milli",
                            "stock_milli",
                            "used_by_other_plans_milli",
                            "available_milli",
                            "shortage_milli",
                        )
                    ],
                ]
                for row in material["rows"]
            ],
        )
    return UIResult("Detail produksi", html, "Inventori")


def _production_form(
    conn: sqlite3.Connection, csrf: str, path: str, data: dict[str, Any], error: str = ""
) -> UIResult:
    today = date.today().isoformat()
    tracked = options(conn, "products", "WHERE id IN (SELECT product_id FROM inventory_items)")
    formulas = [
        (x["id"], x["name"]) for x in conn.execute("SELECT id,name FROM inventory_boms ORDER BY name")
    ]
    fields = '<div class="form-grid">'
    cancel, submit = "/inventory", "Simpan"
    if path == "/inventory/boms/new":
        title, submit, cancel = "Formula produksi baru", "Simpan formula", "/inventory/boms"
        fields += (
            entry("Nama formula", "name", data)
            + choose("Produk hasil", "output_product_id", tracked, data)
            + entry(
                "Kuantitas dasar hasil",
                "output_quantity",
                data,
                "1",
                "number",
                extra='min="0.001" step="0.001"',
            )
            + '</div><div class="line-editor" data-line-editor><div data-rows>'
        )
        for line in data.get("lines") or [{}]:
            fields += (
                '<div class="line-row">'
                + choose(
                    "Produk bahan",
                    "line_product_id",
                    tracked,
                    {"line_product_id": line.get("product_id", "")},
                )
                + entry(
                    "Kuantitas bahan",
                    "line_quantity",
                    {"line_quantity": line.get("quantity", "1")},
                    type_="number",
                    extra='min="0.001" step="0.001"',
                )
                + '<button type="button" class="remove-line" aria-label="Hapus baris">×</button></div>'
            )
        fields += (
            '</div><button type="button" class="button secondary" data-add-line>+ Tambah baris</button></div>'
        )
        return form(
            title,
            "Formula immutable; revisi dibuat sebagai formula baru agar histori produksi tetap sesuai komposisi asal.",
            csrf,
            path,
            fields,
            data,
            cancel,
            submit,
            error,
        )
    if path == "/inventory/transfer-batch":
        title, submit = "Transfer gudang gabungan", "Posting seluruh transfer"
        fields += (
            entry("Tanggal", "date", data, today, "date")
            + entry("Keterangan", "description", data)
            + '</div><div class="line-editor" data-line-editor><div data-rows>'
        )
        for line in data.get("lines") or [{}]:
            fields += (
                '<div class="line-row trade-line">'
                + choose(
                    "Produk", "line_product_id", tracked, {"line_product_id": line.get("product_id", "")}
                )
                + choose(
                    "Gudang asal",
                    "line_from_warehouse_id",
                    options(conn, "warehouses"),
                    {"line_from_warehouse_id": line.get("from_warehouse_id", "")},
                )
                + choose(
                    "Gudang tujuan",
                    "line_to_warehouse_id",
                    options(conn, "warehouses"),
                    {"line_to_warehouse_id": line.get("to_warehouse_id", "")},
                )
                + entry(
                    "Kuantitas",
                    "line_quantity",
                    {"line_quantity": line.get("quantity", "1")},
                    type_="number",
                    extra='min="0.001" step="0.001"',
                )
                + '<button type="button" class="remove-line" aria-label="Hapus baris">×</button></div>'
            )
        fields += (
            '</div><button type="button" class="button secondary" data-add-line>+ Tambah baris</button></div>'
        )
        return form(
            title,
            "Setiap baris menjaga nilai dan jumlah global. Kegagalan satu baris membatalkan seluruh batch.",
            csrf,
            path,
            fields,
            data,
            cancel,
            submit,
            error,
        )
    if path == "/inventory/conversion":
        title, submit, cancel = "Konversi produk", "Posting konversi", "/inventory/conversions"
        fields += (
            choose("Produk asal", "from_product_id", tracked, data)
            + choose("Produk hasil", "to_product_id", tracked, data)
            + choose("Gudang", "warehouse_id", options(conn, "warehouses"), data)
        )
        fields += (
            entry("Tanggal", "date", data, today, "date")
            + entry("Kuantitas asal", "from_quantity", data, "", "number", extra='min="0.001" step="0.001"')
            + entry("Kuantitas hasil", "to_quantity", data, "", "number", extra='min="0.001" step="0.001"')
            + entry("Keterangan", "description", data)
        )
        required = module("business_policy").settings(conn, "product")["values"]["require_conversion_tag"]
        fields += (
            "<p>Tag konversi disimpan sebagai snapshot; perubahan nama atau arsip tag tidak mengubah histori. "
            + ("Minimal satu tag aktif wajib dipilih." if required else "Tag bersifat opsional.")
            + "</p>"
        )
        fields += _tag_fields(conn, data, data.get("tag_ids")).replace(
            "Tag (opsional)", "Tag konversi (wajib)" if required else "Tag konversi (opsional)"
        )
    elif path == "/inventory/plans/new":
        title, submit, cancel = "Rencana produksi baru", "Simpan rencana", "/inventory/plans"
        fields += (
            entry("Nama rencana", "name", data)
            + choose("Formula", "bom_id", formulas, data)
            + choose("Gudang", "warehouse_id", options(conn, "warehouses"), data)
        )
        fields += (
            entry("Tanggal rencana", "date", data, today, "date")
            + entry("Tanggal target", "target_date", data, today, "date")
            + entry("Kuantitas hasil", "quantity", data, "", "number", extra='min="0.001" step="0.001"')
            + entry("Catatan (opsional)", "note", data, required=False)
        )
    else:
        is_execution = path.endswith("/execute")
        title, submit, cancel = (
            ("Laksanakan rencana produksi", "Posting hasil produksi", path.rsplit("/", 1)[0])
            if is_execution
            else ("Produksi dari formula", "Posting produksi", "/inventory/boms")
        )
        if not is_execution:
            fields += (
                choose("Formula", "bom_id", formulas, data)
                + choose("Gudang", "warehouse_id", options(conn, "warehouses"), data)
                + entry("Kuantitas hasil", "quantity", data, "", "number", extra='min="0.001" step="0.001"')
                + entry("Keterangan", "description", data)
            )
        fields += (
            entry("Tanggal produksi", "date", data, today, "date")
            + entry("Biaya tambahan (IDR)", "extra_cost", data, "0", "number")
            + choose(
                "Akun lawan biaya tambahan (opsional)",
                "extra_cost_account_id",
                v.account_options(conn),
                data,
                required=False,
            )
        )
    return form(
        title,
        "Nilai bahan diambil dari Averaging saat produksi; seluruh input dan hasil diposting atomik.",
        csrf,
        path,
        fields + "</div>",
        data,
        cancel,
        submit,
        error,
    )


def _inventory_settings_form(
    conn: sqlite3.Connection, csrf: str, path: str, record_id: str, data: dict[str, Any], error: str = ""
) -> UIResult:
    fields = '<div class="form-grid">'
    if path.startswith("/warehouses/"):
        try:
            old, settings_version = module("inventory").warehouse_settings_snapshot(conn, record_id)
        except ac.ValidationError:
            raise LookupError() from None
        defaults = {
            **old,
            "active": str(old["active"]),
            "expected_settings_version": settings_version,
            **data,
        }
        version = (
            data.get("expected_settings_version", "") if error else defaults["expected_settings_version"]
        )
        fields += '<input type="hidden" name="expected_settings_version" value="' + v.h(version) + '">'
        if error:
            fields += (
                '<p><a href="'
                + v.h(path)
                + '">Muat ulang pengaturan terbaru</a> sebelum mengulang simpan.</p>'
            )
        title, submit, cancel = "Ubah gudang", "Simpan gudang", "/warehouses/" + record_id
        fields += (
            entry("Kode gudang", "code", defaults)
            + entry("Nama gudang", "name", defaults)
            + entry("Alamat", "address", defaults, required=False)
            + area("Deskripsi gudang (opsional)", "description", defaults, required=False).replace(
                'rows="12"', 'rows="4" maxlength="2000"'
            )
            + choose("Status", "active", [("1", "Aktif"), ("0", "Nonaktif")], defaults)
        )
    elif path.endswith("/units"):
        product = conn.execute("SELECT name,unit FROM products WHERE id=?", (record_id,)).fetchone()
        if not product:
            raise LookupError()
        module("configuration").assert_master_active(conn, "products", record_id)
        title, submit, cancel = "Konversi satuan produk", "Simpan satuan", "/inventory/" + record_id
        fields += (
            '<p class="muted">'
            + v.h(product["name"])
            + ": satuan dasar "
            + v.h(product["unit"])
            + ". Faktor 1 berarti satu satuan dasar.</p>"
        )
        fields += entry("Nama satuan", "unit_name", data) + entry(
            "Faktor terhadap satuan dasar",
            "factor",
            data,
            "",
            "number",
            extra='min="0.000001" step="0.000001"',
        )
    else:
        try:
            profile, settings_version = module("inventory").stock_settings_snapshot(conn, record_id)
        except ac.ValidationError:
            raise LookupError() from None
        defaults = {
            "expected_settings_version": settings_version,
            "minimum_quantity": quantity(profile["minimum_quantity_milli"]),
            "inventory_account_id": profile["inventory_account_id"],
            "cogs_account_id": profile["cogs_account_id"],
            **data,
        }
        title, submit, cancel = (
            "Atur stok minimum & mapping",
            "Simpan pengaturan stok",
            "/inventory/" + record_id,
        )
        # Never replace a submitted stale/missing token on error with a fresh one.
        version = (
            data.get("expected_settings_version", "") if error else defaults["expected_settings_version"]
        )
        fields += '<input type="hidden" name="expected_settings_version" value="' + v.h(version) + '">'
        if error:
            fields += (
                '<p><a href="'
                + v.h(path)
                + '">Muat ulang pengaturan terbaru</a> sebelum mengulang simpan.</p>'
            )
        fields += entry(
            "Stok minimum", "minimum_quantity", defaults, "0", "number", extra='min="0" step="0.001"'
        ) + mapping_fields(
            conn,
            defaults,
            [
                ("Akun persediaan", "inventory_account_id", "asset", True),
                ("Akun HPP", "cogs_account_id", "expense", True),
            ],
        )
        fields += '</div><p class="muted">Mapping akun yang sudah mempunyai mutasi tidak dapat diganti. Server mempertahankan posting historis; stok minimum tetap dapat diperbarui.</p>'
        return form(
            title, "Perubahan tersimpan di jejak audit.", csrf, path, fields, data, cancel, submit, error
        )
    return form(
        title,
        "Satuan/faktor yang dipakai disimpan immutable; gudang dengan stok tidak dapat dinonaktifkan.",
        csrf,
        path,
        fields + "</div>",
        data,
        cancel,
        submit,
        error,
    )


def _tag_fields(conn: sqlite3.Connection, data: dict[str, Any], selected: list[str] | None = None) -> str:
    records = module("configuration").list_records(conn, "tag")
    if not records:
        return ""
    html = "<fieldset><legend>Tag (opsional)</legend>"
    for record in records:
        checked = data.get("tag_" + record["id"]) or record["id"] in (selected or [])
        html += f'<label><input type="checkbox" name="tag_{v.h(record["id"])}" value="1" {"checked" if checked else ""}>{v.h(record["name"])}</label>'
    return html + "</fieldset>"


def _materials_page(conn: sqlite3.Connection, actor: sqlite3.Row) -> UIResult:
    records = module("inventory").list_material_requests(conn)
    html = v.page_heading(
        "INVENTORI / MATERIAL",
        "Permintaan & pemakaian material",
        "Permintaan tidak memposting jurnal. Pengeluaran dan pengembalian material mempertahankan kuantitas, biaya asli, serta tag per kejadian.",
        action_link("/inventory/materials/new", "+ Permintaan baru", actor),
    )
    html += panel(
        "Permintaan material",
        ["Permintaan", "Tanggal", "Gudang", "Status", "Sisa qty"],
        [
            [
                v.link("/inventory/materials/" + x["id"], x["name"]),
                v.h(x["effective_date"]),
                v.h(x["warehouse"]),
                v.badge(
                    {"open": "Belum dipenuhi", "partial": "Sebagian", "fulfilled": "Terpenuhi"}.get(
                        x["status"], x["status"]
                    )
                ),
                quantity(sum(line["remaining_milli"] for line in x["lines"])),
            ]
            for x in records
        ],
    )
    return UIResult("Material", html, "Inventori")


def _material_detail(conn: sqlite3.Connection, actor: sqlite3.Row, request_id: str) -> UIResult:
    record = module("inventory").get_material_request(conn, request_id)
    from .material_workflow_ui import detail_actions, history_panel

    action = detail_actions(conn, actor, record)
    html = v.page_heading(
        "MATERIAL / PERMINTAAN",
        record["name"],
        record["effective_date"] + " · " + record["warehouse"],
        action,
    )
    html += panel(
        "Kuantitas permintaan",
        ["Produk", "Diminta", "Dipenuhi bersih", "Belum dipenuhi", "Sisa permintaan aktif"],
        [
            [
                v.link("/inventory/" + x["product_id"], x["sku"] + " · " + x["name"]),
                quantity(x["quantity_milli"]),
                quantity(x["fulfilled_milli"]),
                quantity(x["remaining_milli"]),
                quantity(x["remaining_milli"] if record["workflow_state"] == "submitted" else 0),
            ]
            for x in record["lines"]
        ],
    )
    html += history_panel(record)
    for issue in record["issues"]:
        actions = v.link("/inventory/operations/" + issue["operation_id"], "Telusuri mutasi →")
        if not issue["issue_reversed"] and any(
            line["quantity_milli"] > line["returned_milli"] for line in issue["lines"]
        ):
            actions += action_link(
                "/inventory/materials/" + request_id + "/return/" + issue["operation_id"],
                "Kembalikan material",
                actor,
            )
        html += panel(
            "Pengeluaran "
            + issue["effective_date"]
            + " · versi permintaan "
            + str(issue["request_revision"]),
            ["Produk", "Keluar", "Dikembalikan", "Nilai keluar asli"],
            [
                [
                    v.h(x["name"]),
                    quantity(x["quantity_milli"]),
                    quantity(x["returned_milli"]),
                    ac.amount_display(x["cost_minor"]),
                ]
                for x in issue["lines"]
            ],
            actions,
        )
    return UIResult("Detail material", html, "Inventori")


def _material_form(
    conn: sqlite3.Connection,
    csrf: str,
    path: str,
    data: dict[str, Any],
    request_id: str | None = None,
    issue_id: str | None = None,
    error: str = "",
) -> UIResult:
    from .material_workflow import ensure_enabled

    if not issue_id:
        ensure_enabled(conn)
        if (
            request_id
            and module("inventory").get_material_request(conn, request_id)["workflow_state"] != "submitted"
        ):
            raise ac.ValidationError("Ajukan draf sebelum pengeluaran material.")
    today = date.today().isoformat()
    tracked = options(conn, "products", "WHERE id IN (SELECT product_id FROM inventory_items)")
    fields = '<div class="form-grid">'
    cancel = "/inventory/materials/" + request_id if request_id else "/inventory/materials"
    if not request_id:
        title, submit = "Permintaan material baru", "Simpan permintaan"
        fields += (
            entry("Nama permintaan", "name", data)
            + entry("Tanggal permintaan", "date", data, today, "date")
            + choose("Gudang", "warehouse_id", options(conn, "warehouses"), data)
            + entry("Keterangan (opsional)", "description", data, required=False)
            + "</div>"
            + _tag_fields(conn, data)
        )
        fields += '<div class="line-editor" data-line-editor><div data-rows>'
        for line in data.get("lines") or [{}]:
            fields += (
                '<div class="line-row">'
                + choose(
                    "Produk bahan",
                    "line_product_id",
                    tracked,
                    {"line_product_id": line.get("product_id", "")},
                )
                + entry(
                    "Kuantitas diminta",
                    "line_quantity",
                    {"line_quantity": line.get("quantity", "1")},
                    type_="number",
                    extra='min="0.001" step="0.001"',
                )
                + '<button type="button" class="remove-line" aria-label="Hapus baris">×</button></div>'
            )
        fields += (
            '</div><button type="button" class="button secondary" data-add-line>+ Tambah baris</button></div>'
        )
    else:
        record = module("inventory").get_material_request(conn, request_id)
        if issue_id:
            issue = next((x for x in record["issues"] if x["operation_id"] == issue_id), None)
            if not issue:
                raise LookupError()
            title, submit = "Pengembalian material", "Posting pengembalian"
            fields += (
                entry("Tanggal pengembalian", "date", data, today, "date")
                + entry("Alasan", "reason", data)
                + "</div>"
            )
            fields += v.table(
                ["Produk", "Keluar", "Sudah kembali", "Jumlah dikembalikan"],
                [
                    [
                        v.h(x["name"]),
                        quantity(x["quantity_milli"]),
                        quantity(x["returned_milli"]),
                        entry(
                            "Kembalikan " + x["name"],
                            "returned_" + x["id"],
                            data,
                            "0",
                            "number",
                            extra='min="0" step="0.001"',
                        ),
                    ]
                    for x in issue["lines"]
                ],
            )
        else:
            title, submit = "Pengeluaran material", "Posting pengeluaran"
            fields += (
                entry("Tanggal pengeluaran", "date", data, today, "date")
                + entry("Keterangan (opsional)", "description", data, required=False)
                + choose(
                    "Akun WIP / beban tujuan (opsional)",
                    "offset_account_id",
                    v.account_options(conn),
                    data,
                    required=False,
                )
                + "</div>"
            )
            fields += v.table(
                ["Produk", "Sisa permintaan", "Dikeluarkan"],
                [
                    [
                        v.h(x["name"]),
                        quantity(x["remaining_milli"]),
                        entry(
                            "Keluarkan " + x["name"],
                            "issued_" + x["id"],
                            data,
                            quantity(x["remaining_milli"]),
                            "number",
                            extra='min="0" step="0.001"',
                        ),
                    ]
                    for x in record["lines"]
                    if x["remaining_milli"] > 0
                ],
            )
            fields += '<p class="muted">Tag pengeluaran mengikuti snapshot permintaan. Kosongkan akun tujuan untuk mapping WIP otomatis. Akun kontrol persediaan tidak boleh menjadi akun tujuan.</p>'
    return form(
        title,
        "Jumlah melebihi permintaan, stok negatif, periode terkunci dan pengembalian yang merusak downstream cost ditolak server.",
        csrf,
        path,
        fields,
        data,
        cancel,
        submit,
        error,
    )


def _bundles_page(conn: sqlite3.Connection, actor: sqlite3.Row, version_id: str | None = None) -> UIResult:
    inventory = module("inventory")
    if version_id:
        record = inventory.get_bundle(conn, version_id)
        html = v.page_heading(
            "PRODUK PAKET / VERSI " + str(record["version"]),
            record["name"],
            record["product_name"] + " · berlaku " + record["effective_from"],
            v.link("/inventory/bundles", "← Daftar versi", "button secondary"),
        )
        html += panel(
            "Komposisi per " + quantity(record["quantity_milli"]) + " " + record["unit"],
            ["Produk", "Kuantitas dasar"],
            [
                [v.h(x["sku"] + " · " + x["name"]), quantity(x["quantity_milli"]) + " " + v.h(x["unit"])]
                for x in record["lines"]
            ],
        )
        return UIResult("Komposisi paket", html, "Inventori")
    records = inventory.list_bundles(conn)
    html = v.page_heading(
        "PRODUK / PAKET",
        "Komposisi paket berversi",
        "Induk paket nonstok; komponen menggerakkan persediaan dan HPP. Transaksi menyimpan versi serta biaya komponen asal untuk retur.",
        action_link("/inventory/bundles/new", "+ Versi paket baru", actor),
    )
    html += panel(
        "Seluruh versi",
        ["Nama versi", "Produk induk", "Versi", "Berlaku mulai", "Kuantitas dasar"],
        [
            [
                v.link("/inventory/bundles/" + x["id"], x["name"]),
                v.h(x["product_name"]),
                v.h(x["version"]),
                v.h(x["effective_from"]),
                quantity(x["quantity_milli"]),
            ]
            for x in records
        ],
    )
    return UIResult("Produk paket", html, "Inventori")


def _bundle_form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> UIResult:
    parents = options(conn, "products", "WHERE id NOT IN (SELECT product_id FROM inventory_items)")
    fields = (
        '<div class="form-grid">'
        + entry("Nama versi paket", "name", data)
        + choose("Produk induk nonstok", "product_id", parents, data)
        + entry("Kuantitas dasar induk", "quantity", data, "1", "number", extra='min="0.001" step="0.001"')
        + entry("Berlaku mulai", "effective_from", data, date.today().isoformat(), "date")
        + '</div><div class="line-editor" data-line-editor><div data-rows>'
    )
    for line in data.get("lines") or [{}]:
        fields += (
            '<div class="line-row">'
            + choose(
                "Produk komponen",
                "line_product_id",
                options(conn, "products"),
                {"line_product_id": line.get("product_id", "")},
            )
            + entry(
                "Kuantitas komponen",
                "line_quantity",
                {"line_quantity": line.get("quantity", "1")},
                type_="number",
                extra='min="0.001" step="0.001"',
            )
            + '<button type="button" class="remove-line" aria-label="Hapus baris">×</button></div>'
        )
    fields += (
        '</div><button type="button" class="button secondary" data-add-line>+ Tambah baris</button></div>'
    )
    return form(
        "Versi paket baru",
        "Revisi dibuat sebagai versi baru. Siklus komposisi, kuantitas tidak presisi, dan pemakaian versi sebelum tanggal berlaku ditolak.",
        csrf,
        "/inventory/bundles/new",
        fields,
        data,
        "/inventory/bundles",
        "Simpan komposisi paket",
        error,
    )


def _assets_page(conn: sqlite3.Connection, actor: sqlite3.Row) -> UIResult:
    assets = module("fixed_assets").list_assets(conn)
    html = v.page_heading(
        "ASET / RIWAYAT NILAI",
        "Aset tetap",
        "Perolehan, penyusutan, upgrade, dan pelepasan mempertahankan seluruh jurnal asal.",
        action_link("/assets/new", "+ Daftarkan aset", actor),
    )
    html += v.link("/assets/automation", "Otomatisasi penyusutan & antrean", "button secondary")
    html += panel(
        "Daftar aset",
        ["Nama", "Tanggal perolehan", "Metode", "Status", "Biaya", "Akumulasi", "Nilai buku"],
        [
            [
                v.link("/assets/" + x["id"], x["name"]),
                v.h(x["acquisition_date"]),
                v.h(x["method"]),
                v.badge(x["status"]),
                ac.amount_display(x["cost_minor"]),
                ac.amount_display(x["accumulated_minor"]),
                ac.amount_display(x["book_value_minor"]),
            ]
            for x in assets
        ],
    )
    return UIResult("Aset tetap", html, "Aset tetap")


def _asset_detail(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    asset_id: str,
    *,
    history_rows: Iterable[dict[str, Any]] | None = None,
) -> UIResult:
    assets = module("fixed_assets")
    item = assets.asset_summary(conn, asset_id)
    unavailable = depreciation_unavailable_reason(item)
    actions = ""
    if item["status"] != "disposed":
        actions = (
            (
                action_link("/assets/" + asset_id + "/depreciate", "Penyusutan", actor)
                if not unavailable
                else ""
            )
            + action_link("/assets/" + asset_id + "/upgrade", "Upgrade", actor)
            + action_link("/assets/" + asset_id + "/dispose", "Jual / lepas", actor)
            + action_link("/assets/" + asset_id + "/correct-cost", "Koreksi biaya", actor)
        )
    else:
        actions = action_link("/assets/" + asset_id + "/restore", "Pulihkan pelepasan", actor)
    html = v.page_heading(
        "ASET / DETAIL",
        item["name"],
        "Tanggal perolehan " + item["acquisition_date"] + " · " + item["method"],
        actions,
    )
    if unavailable:
        html += '<p class="alert" role="note">Penyusutan manual tidak tersedia: ' + v.h(unavailable) + "</p>"
    html += (
        '<section class="metrics">'
        + "".join(
            f'<article class="metric"><span>{v.h(label)}</span><strong>{ac.amount_display(item[key])}</strong></article>'
            for label, key in [
                ("Biaya terkini (termasuk upgrade/koreksi)", "cost_minor"),
                ("Akumulasi penyusutan", "accumulated_minor"),
                ("Nilai buku", "book_value_minor"),
                ("Nilai residu", "residual_minor"),
            ]
        )
        + "</section>"
    )
    from .asset_basis_ui import render as asset_basis

    html += asset_basis(conn, item)
    rows = []
    for event in assets.asset_history(conn, asset_id) if history_rows is None else history_rows:
        rows.append(
            [
                v.h(event["effective_date"]),
                v.link(
                    "/assets/" + asset_id + "/corrections/" + event["id"],
                    event["event_type"] + " · Lihat bukti",
                )
                if event["event_type"] in {"cost_correction", "restore_disposal"}
                else v.h(event["event_type"]),
                v.h(event.get("period_month") or "—"),
                ac.amount_display(event["amount_minor"]),
                v.link("/documents/" + event["document_id"], "Jurnal →")
                if event.get("document_id") and v.can_read("/documents/" + event["document_id"])
                else "Jurnal tercatat"
                if event.get("document_id")
                else "Tanpa posting nominal nol"
                if event["amount_minor"] == 0
                else "Referensi jurnal belum tersedia",
                v.h(
                    event.get("description")
                    or ("Rincian historis belum tersedia" if not event.get("detail_available", 1) else "")
                ),
            ]
        )
    html += panel(
        "Seluruh histori aset" if history_rows is None else "Histori aset · halaman tersimpan",
        ["Tanggal", "Peristiwa", "Periode", "Nominal", "Jurnal", "Keterangan"],
        rows,
    )
    return UIResult("Detail aset", html, "Aset tetap")


def _asset_form(
    conn: sqlite3.Connection,
    csrf: str,
    action: str,
    data: dict[str, Any],
    asset_id: str | None = None,
    error: str = "",
) -> UIResult:
    today = date.today().isoformat()
    fields = '<div class="form-grid">'
    if not asset_id:
        title, submit, cancel = "Daftarkan aset tetap", "Daftarkan & posting", "/assets"
        fields += (
            entry("Nama aset", "name", data)
            + entry("Tanggal posting perolehan", "date", data, today, "date")
            + entry("Tanggal perolehan asli (opsional)", "acquisition_date", data, "", "date", False)
        )
        fields += (
            entry("Biaya perolehan (IDR)", "cost", data, "", "number")
            + entry("Nilai residu (IDR)", "residual", data, "0", "number")
            + entry(
                "Masa manfaat (bulan)",
                "useful_life_months",
                data,
                "12",
                "number",
                extra='min="0" max="1200" step="1"',
            )
        )
        fields += choose(
            "Metode penyusutan",
            "method",
            [
                ("straight_line", "Garis lurus"),
                ("declining_100", "Saldo menurun 100%"),
                ("declining_150", "Saldo menurun 150%"),
                ("declining_200", "Saldo menurun 200%"),
                ("none", "Tidak disusutkan"),
            ],
            data,
            "straight_line",
        )
        fields += (
            entry("Mulai penyusutan", "start_month", data, today[:7], "month")
            + entry("Akumulasi sebelumnya (IDR)", "prior_accumulated", data, "0", "number")
            + entry("Akumulasi sampai bulan (opsional)", "prior_through_month", data, "", "month", False)
        )
        fields += mapping_fields(
            conn,
            data,
            [
                ("Akun aset", "asset_account_id", "asset", True),
                ("Akun akumulasi", "accumulated_account_id", "asset", True),
                ("Akun beban penyusutan", "expense_account_id", "expense", True),
                ("Akun lawan (opsional, default bank)", "counter_account_id", None, False),
            ],
        )
    elif action.endswith("/depreciate"):
        item = module("fixed_assets").asset_summary(conn, asset_id)
        unavailable = depreciation_unavailable_reason(item)
        if unavailable:
            return UIResult(
                "Penyusutan tidak tersedia",
                v.page_heading(
                    "ASET / PENYUSUTAN",
                    "Penyusutan manual tidak tersedia",
                    unavailable,
                    v.link("/assets/" + asset_id, "Kembali ke aset", "button secondary"),
                ),
                "Aset tetap",
                status="422 Unprocessable Entity",
            )
        title, submit, cancel = "Posting penyusutan bulanan", "Posting penyusutan", "/assets/" + asset_id
        fields += entry("Periode penyusutan", "month", data, item.get("next_month") or today[:7], "month")
    elif action.endswith("/upgrade"):
        title, submit, cancel = "Upgrade aset", "Posting upgrade", "/assets/" + asset_id
        fields += (
            entry("Tanggal upgrade", "date", data, today, "date")
            + entry("Tambahan biaya (IDR)", "amount", data, "", "number")
            + entry(
                "Tambahan masa manfaat (bulan)",
                "additional_life_months",
                data,
                "0",
                "number",
                extra='min="0" step="1"',
            )
        )
        fields += choose(
            "Akun lawan (opsional)", "counter_account_id", v.account_options(conn), data, required=False
        ) + entry("Keterangan", "description", data)
    else:
        title, submit, cancel = "Jual / lepas aset", "Posting pelepasan", "/assets/" + str(asset_id)
        fields += (
            entry("Tanggal pelepasan", "date", data, today, "date")
            + entry("Hasil penjualan (IDR, 0 jika dilepas)", "proceeds", data, "0", "number")
            + entry("Keterangan", "description", data)
        )
        fields += mapping_fields(
            conn,
            data,
            [
                ("Akun penerimaan (opsional)", "bank_account_id", "asset", False),
                ("Akun laba pelepasan (opsional)", "gain_account_id", "revenue", False),
                ("Akun rugi pelepasan (opsional)", "loss_account_id", "expense", False),
            ],
        )
    return form(
        title,
        "Perhitungan dan pembulatan lokal terdokumentasi; kesetaraan formula sumber belum diklaim. Periode terkunci ditolak.",
        csrf,
        action,
        fields + "</div>",
        data,
        cancel,
        submit,
        error,
    )


TRADE_KINDS = {
    "quote": "Penawaran",
    "order": "Pemesanan",
    "delivery": "Pengiriman",
    "invoice": "Tagihan",
    "return": "Retur",
    "payment": "Pembayaran",
    "advance": "Uang muka",
    "memo": "Memo",
}
TRADE_SIDES = {"purchase": "Pembelian", "sale": "Penjualan"}


def _configuration_inputs(
    conn: sqlite3.Connection, entity: str, data: dict[str, Any], common: bool = True
) -> str:
    configuration = module("configuration")
    fields = entry("Referensi (opsional sesuai aturan bisnis)", "reference", data, required=False) + entry(
        "Sales (opsional)", "sales_person", data, required=False
    )
    terms = [(x["id"], x["name"]) for x in configuration.list_records(conn, "term")]
    fields += choose("Termin pembayaran (opsional)", "term_id", terms, data, required=False)
    tags = configuration.list_records(conn, "tag")
    selected_tags = data.get("tag_ids") or []
    if tags:
        fields += "<fieldset><legend>Tag transaksi</legend>"
        for record in tags:
            selected = record["id"] in selected_tags or data.get("tag_" + record["id"])
            fields += f'<label><input type="checkbox" name="tag_{v.h(record["id"])}" value="1" {"checked" if selected else ""}>{v.h(record["name"])}</label>'
        fields += "</fieldset>"
    if not common:
        fields = ""
    for record in configuration.list_records(conn, "custom_field"):
        attributes = record["attributes"]
        if attributes["entity"] != entity:
            continue
        field_id = record["id"]
        name = "custom_" + field_id
        custom_values = data.get("custom_fields") or {}
        value = data.get(name, custom_values.get(field_id, ""))
        field_data = {name: str(value).lower() if isinstance(value, bool) else value}
        label = record["name"] + (" *" if attributes["required"] else " (opsional)")
        if attributes["field_type"] in {"select", "boolean"}:
            choices = (
                [(x, x) for x in attributes.get("options", [])]
                if attributes["field_type"] == "select"
                else [("true", "Ya"), ("false", "Tidak")]
            )
            fields += choose(label, name, choices, field_data, required=attributes["required"])
        else:
            type_ = {"number": "number", "date": "date"}.get(attributes["field_type"], "text")
            fields += entry(
                label,
                name,
                field_data,
                type_=type_,
                required=attributes["required"],
                extra='step="0.000001"' if type_ == "number" else "",
            )
    return fields


def _editor_metadata(values: dict[str, Any]) -> dict[str, Any]:
    result = _clean(values)
    result["tag_ids"] = [
        name.removeprefix("tag_") for name, value in values.items() if name.startswith("tag_") and value
    ]
    result["custom_fields"] = {
        name.removeprefix("custom_"): value
        for name, value in values.items()
        if name.startswith("custom_") and value != ""
    }
    result["fee_ids"] = (
        [
            name.removeprefix("fee_")
            for name, value in values.items()
            if name.startswith("fee_") and name != "fee_ids" and value
        ]
        if any(name.startswith("fee_") and name != "fee_ids" for name in values)
        else values.get("fee_ids", [])
    )
    return {
        name: value
        for name, value in result.items()
        if not name.startswith(("tag_", "custom_", "fee_")) or name in {"tag_ids", "custom_fields", "fee_ids"}
    }


def _trade_page(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> UIResult:
    side = params.get("side", "purchase")
    kind = params.get("kind", "invoice")
    if side not in TRADE_SIDES or kind not in TRADE_KINDS:
        raise ac.ValidationError("Sisi atau jenis dokumen tidak tersedia.")
    actions = (
        action_link(url("/trade/new", side=side, kind=kind), "+ Buat " + TRADE_KINDS[kind].lower(), actor)
        if kind in {"quote", "order", "delivery", "invoice"}
        else ""
    )
    actions += action_link(url("/trade/payment", side=side), "Pembayaran gabungan", actor) + action_link(
        url("/trade/advance", side=side), "Uang muka", actor
    )
    if side == "purchase":
        actions += v.link("/trade/schedules", "Jadwal pembelian", "button secondary")
    html = v.page_heading(
        "TRANSAKSI / " + TRADE_SIDES[side].upper(),
        TRADE_KINDS[kind] + " " + TRADE_SIDES[side].lower(),
        "Dokumen sumber, pergerakan stok, pembayaran, dan jurnal terhubung tanpa posting ganda.",
        actions,
    )
    html += (
        '<div class="tabs">'
        + "".join(
            v.link(url("/trade", side=key, kind=kind), label, "active" if key == side else "")
            for key, label in TRADE_SIDES.items()
        )
        + "</div>"
    )

    # Keep frequent documents together; less frequent documents remain reachable
    # in the module without adding more permanent sidebar entries.
    def trade_tab(key: str) -> str:
        active = key == kind
        return (
            f'<a href="{v.h(url("/trade", side=side, kind=key))}"'
            + (' class="active" aria-current="page"' if active else "")
            + f">{v.h(TRADE_KINDS[key])}</a>"
        )

    primary_kinds = ("invoice", "delivery", "order", "quote")
    other_kinds = ("return", "payment", "advance", "memo")
    html += (
        '<nav class="trade-document-nav" aria-label="Jenis dokumen '
        + v.h(TRADE_SIDES[side].lower())
        + '"><div class="tabs">'
        + "".join(trade_tab(key) for key in primary_kinds)
        + '</div><details class="trade-other-documents"'
        + (" open" if kind in other_kinds else "")
        + '><summary>Dokumen lainnya</summary><div class="tabs">'
        + "".join(trade_tab(key) for key in other_kinds)
        + "</div></details></nav>"
    )
    html += (
        '<form class="report-filters" method="get" action="/trade">'
        + f'<input type="hidden" name="side" value="{v.h(side)}"><input type="hidden" name="kind" value="{v.h(kind)}">'
        + entry("Cari nomor, kontak atau keterangan", "q", params, required=False)
        + entry("Dari (opsional)", "start", params, type_="date", required=False)
        + entry("Sampai (opsional)", "end", params, type_="date", required=False)
        + choose("Kontak", "contact_id", options(conn, "contacts"), params, required=False)
        + choose("Dokumen memuat produk", "product_id", options(conn, "products"), params, required=False)
        + choose(
            "Gudang pada baris produk", "warehouse_id", options(conn, "warehouses"), params, required=False
        )
        + entry("Total minimal (IDR)", "amount_min", params, type_="number", required=False)
        + entry("Total maksimal (IDR)", "amount_max", params, type_="number", required=False)
        + entry("Jatuh tempo mulai", "due_start", params, type_="date", required=False)
        + entry("Jatuh tempo sampai", "due_end", params, type_="date", required=False)
        + choose(
            "Status dokumen",
            "status",
            [(item, item) for item in ["open", "accepted", "rejected", "cancelled", "posted", "void"]],
            params,
            required=False,
        )
        + choose(
            "Tag",
            "tag_id",
            [(item["id"], item["name"]) for item in module("configuration").list_records(conn, "tag")],
            params,
            required=False,
        )
        + entry("Nama sales mengandung", "sales", params, required=False)
        + entry("Region pengiriman mengandung", "region", params, required=False)
        + (
            choose(
                "Pelunasan",
                "paid_status",
                [
                    (key, label)
                    for key, label in [
                        ("paid", "Lunas"),
                        ("partial", "Sebagian"),
                        ("unpaid", "Belum dibayar"),
                        ("credit", "Saldo kredit"),
                        ("void", "Dibatalkan"),
                    ]
                ],
                params,
                required=False,
            )
            + entry("Ada pembayaran mulai", "paid_start", params, type_="date", required=False)
            + entry("Ada pembayaran sampai", "paid_end", params, type_="date", required=False)
            if kind == "invoice"
            else ""
        )
        + '<button class="button primary" type="submit">Terapkan filter</button></form>'
    )
    rows = []
    with transaction(conn):
        page = history.collect_page(module("master_workflows").iter_trade_records(conn, params), params)
    records = page.items
    from .trade_navigation import detail_query, list_context

    context_query = detail_query(list_context(conn, params, side, kind, prefixed=False))
    for item in records:
        rows.append(
            [
                v.link("/trade/" + item["id"] + context_query, item["number"], "doc-link"),
                v.h(item["effective_date"]),
                v.h(item.get("contact_name", "")),
                v.badge(
                    item.get("settlement_status", item["status"]),
                    "mint" if item["status"] == "posted" else "amber",
                ),
                ac.amount_display(item["total_minor"]),
                ac.amount_display(item.get("open_minor", 0)) if kind == "invoice" else "—",
            ]
        )
    exports = v.link(
        url("/trade/export", **{**params, "side": side, "kind": kind, "mode": "transaction"}),
        "CSV per transaksi",
    ) + v.link(
        url("/trade/export", **{**params, "side": side, "kind": kind, "mode": "line"}), "CSV per produk"
    )
    if kind in {"quote", "order"}:
        exports += action_link(
            url("/trade/bulk", **{**params, "side": side, "kind": kind}), "Aksi status massal", actor
        )
    html += (
        '<p role="status">'
        + str(page.total)
        + " dokumen sesuai filter. Filter produk dan gudang harus cocok pada baris yang sama. Tanggal pembayaran berarti ada alokasi pembayaran/uang muka aktif dalam rentang tersebut.</p>"
    )
    html += panel(
        "Dokumen " + TRADE_SIDES[side].lower(),
        ["Nomor", "Tanggal", "Kontak", "Status", "Total", "Sisa tagihan"],
        rows,
        exports,
    )
    html += history.pager("/trade", params, page)
    return UIResult(TRADE_SIDES[side], html, TRADE_SIDES[side])


def _bulk_trade_form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> UIResult:
    try:
        filters = (
            json.loads(data["filters_json"])
            if data.get("filters_json")
            else {key: str(value) for key, value in data.items() if key not in {"key", "intent"}}
        )
    except (ValueError, TypeError):
        raise ac.ValidationError("Filter aksi massal tidak valid.") from None
    if (
        not isinstance(filters, dict)
        or any(not isinstance(value, str) for value in filters.values())
        or filters.get("kind") not in {"quote", "order"}
    ):
        raise ac.ValidationError("Aksi massal hanya untuk penawaran/pemesanan belum terposting.")
    with transaction(conn):
        page = history.collect_page(module("master_workflows").iter_trade_records(conn, filters), filters)
    records = page.items
    fields = (
        '<input type="hidden" name="filters_json" value="' + v.h(json.dumps(filters, sort_keys=True)) + '">'
    )
    fields += choose(
        "Status tujuan",
        "status",
        [("accepted", "Diterima"), ("rejected", "Ditolak"), ("cancelled", "Dibatalkan")],
        data,
    )
    rows = []
    for item in records:
        if item["status"] not in {"open", "accepted"}:
            continue
        checked = "checked" if data.get("doc_" + item["id"]) else ""
        rows.append(
            [
                f'<label><input type="checkbox" name="doc_{v.h(item["id"])}" value="1" {checked}>Pilih {v.h(item["number"])}</label>',
                v.link("/trade/" + item["id"], item["number"]),
                v.h(item["contact_name"]),
                v.h(item["status"]),
                ac.amount_display(item["total_minor"]),
            ]
        )
    fields += v.table(["Pilih (maksimal 100)", "Dokumen", "Kontak", "Status", "Total"], rows)
    fields += history.pager("/trade/bulk", {**filters, "intent": data.get("key", "")}, page)
    fields += "<p>Semua pilihan diproses atomik. Bila satu dokumen sudah dikonversi, terkunci atau berubah, seluruh batch dibatalkan. Tidak ada perubahan nominal atau jurnal melalui aksi massal.</p>"
    return form(
        "Ubah status massal",
        str(page.total)
        + " dokumen cocok dengan filter; pilihan pada halaman ini saja, hanya status terbuka/diterima ditawarkan.",
        csrf,
        "/trade/bulk",
        fields,
        data,
        url("/trade", **filters),
        "Terapkan pada pilihan",
        error,
    )


def _trade_records(conn: sqlite3.Connection, params: dict[str, str]) -> list[dict[str, Any]]:
    return list(module("master_workflows").trade_records(conn, params))


def _csv_text(value: Any) -> str:
    raw = str(value)
    return "'" + raw if raw.lstrip().startswith(("=", "+", "-", "@")) else raw


def _trade_export(
    conn: sqlite3.Connection, params: dict[str, str], actor: sqlite3.Row | None = None
) -> UIResult:
    mode = params.get("mode", "transaction")
    if mode not in {"transaction", "line"}:
        raise ac.ValidationError("Mode ekspor tidak tersedia.")

    def rows() -> Iterator[list[str]]:
        base = ["id", "number", "side", "kind", "date", "due_date", "contact", "status", "ledger_document_id"]
        yield (
            base
            + (
                [
                    "description",
                    "subtotal_idr",
                    "tax_idr",
                    "shipping_idr",
                    "withholding_idr",
                    "total_idr",
                    "open_idr",
                ]
                if mode == "transaction"
                else [
                    "line_id",
                    "sku",
                    "product",
                    "quantity",
                    "unit_price_idr",
                    "discount_idr",
                    "tax_idr",
                    "line_total_idr",
                    "cost_idr",
                    "transaction_total_once_idr",
                ]
            )
        )
        for record in module("master_workflows").iter_trade_records(conn, params):
            row = [
                record["id"],
                _csv_text(record["number"]),
                record["side"],
                record["kind"],
                record["effective_date"],
                record.get("due_date") or "",
                _csv_text(record["contact_name"]),
                record["status"],
                record.get("ledger_document_id") or "",
            ]
            if mode == "transaction":
                yield (
                    row
                    + [
                        _csv_text(record["description"]),
                        dec(record["subtotal_minor"]),
                        dec(record["tax_minor"]),
                        dec(record["shipping_minor"]),
                        dec(record["withholding_minor"]),
                        dec(record["total_minor"]),
                        dec(record.get("open_minor", 0)),
                    ]
                )
            else:
                lines = [
                    line
                    for line in module("trade").get_document(conn, record["id"])["lines"]
                    if (not params.get("product_id") or line["product_id"] == params["product_id"])
                    and (not params.get("warehouse_id") or line["warehouse_id"] == params["warehouse_id"])
                ]
                for index, line in enumerate(lines):
                    yield (
                        row
                        + [
                            line["id"],
                            _csv_text(line.get("sku", "")),
                            _csv_text(line.get("product_name", line["description"])),
                            quantity(line["quantity_milli"]),
                            dec(line["unit_price_minor"]),
                            dec(line["discount_minor"]),
                            dec(line["tax_minor"]),
                            dec(line["total_minor"]),
                            dec(line["cost_minor"]),
                            dec(record["total_minor"]) if index == 0 else "",
                        ]
                    )

    filename = (
        "lajur-" + params.get("side", "purchase") + "-" + params.get("kind", "invoice") + "-" + mode + ".csv"
    )
    if actor is None:
        target = io.StringIO(newline="")
        csv.writer(target).writerows(rows())
        return UIResult(
            body=("\ufeff" + target.getvalue()).encode(),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="' + filename + '"')],
        )
    stream = history.spool_csv(conn, actor, "trade", params, rows())
    buffered = []
    size = 0
    for block in stream:
        buffered.append(block)
        size += len(block)
        if size > 1024 * 1024:
            break
    else:
        return UIResult(
            body=b"".join(buffered),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="' + filename + '"')],
        )

    def remaining() -> Iterator[bytes]:
        try:
            yield from buffered
            yield from stream
        finally:
            if close := getattr(stream, "close", None):
                close()

    return UIResult(
        stream=remaining(),
        content_type="text/csv; charset=utf-8",
        headers=[("Content-Disposition", 'attachment; filename="' + filename + '"')],
    )


def _trade_print(conn: sqlite3.Connection, doc_id: str) -> UIResult:
    record = module("trade").get_document(conn, doc_id)
    from .document_snapshots import contact_address

    identity = record["identity_snapshot"]
    company = identity["company"]
    contact = identity["contact"] or {"name": "Internal"}
    title = TRADE_KINDS[record["kind"]] + " " + TRADE_SIDES[record["side"]].lower()
    html = (
        '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + v.h(record["number"])
        + ' · Lajur</title><link rel="stylesheet" href="/static/app.css"></head><body class="trade-document-print"><main><p class="small">Dokumen lokal · gunakan Cmd+P atau menu cetak browser untuk mencetak / menyimpan PDF.</p>'
    )
    html += v.page_heading(company["name"], title, record["number"])
    if identity["notice"]:
        html += '<p class="alert" role="note">' + v.h(identity["notice"]) + "</p>"
    if company.get("logo_sha256"):
        html += (
            '<img width="120" alt="Logo perusahaan pada dokumen" src="/trade/'
            + v.h(doc_id)
            + '/snapshot-logo">'
        )
    company_details = [
        str(company.get(field) or "") for field in ["billing_address", "email", "phone", "tax_number"]
    ]
    if any(company_details):
        html += (
            '<section class="panel editor"><p>'
            + "<br>".join(v.h(value) for value in company_details if value)
            + "</p></section>"
        )
    html += (
        '<section class="panel editor"><dl><dt>Kontak</dt><dd>'
        + v.h(contact["name"])
        + "</dd><dt>Alamat</dt><dd>"
        + v.h(contact_address(identity))
        + "</dd><dt>Tanggal</dt><dd>"
        + v.h(record["effective_date"])
        + "</dd><dt>Jatuh tempo</dt><dd>"
        + v.h(record.get("due_date") or "—")
        + "</dd><dt>Status</dt><dd>"
        + v.h(record["status"])
        + "</dd></dl><p>"
        + v.h(record["description"])
        + "</p></section>"
    )
    html += panel(
        "Rincian",
        ["Produk / keterangan", "Kuantitas", "Harga satuan", "Diskon", "Pajak", "Jumlah"],
        [
            [
                v.h(x["description"]),
                quantity(x["quantity_milli"]),
                ac.amount_display(x["unit_price_minor"]),
                ac.amount_display(x["discount_minor"]),
                ac.amount_display(x["tax_minor"]),
                ac.amount_display(x["total_minor"]),
            ]
            for x in record["lines"]
        ],
    )
    balance = ""
    if record["kind"] == "invoice" and record["status"] == "posted":
        amount = int(record["open_minor"])
        label = (
            "Saldo kredit berdasarkan transaksi tercatat"
            if amount < 0
            else "Sisa tagihan berdasarkan transaksi tercatat"
        )
        balance = (
            "<dl><dt>"
            + v.h(label)
            + "</dt><dd><strong>"
            + ac.amount_display(abs(amount))
            + '</strong></dd></dl><p class="small">Saldo mencakup semua transaksi tercatat, termasuk yang bertanggal mendatang.</p>'
        )
    html += (
        '<section class="panel editor"><dl><dt>Subtotal</dt><dd>'
        + ac.amount_display(record["subtotal_minor"])
        + "</dd><dt>Pajak</dt><dd>"
        + ac.amount_display(record["tax_minor"])
        + "</dd><dt>Ongkir</dt><dd>"
        + ac.amount_display(record["shipping_minor"])
        + "</dd><dt>Pemotongan</dt><dd>"
        + ac.amount_display(record["withholding_minor"])
        + "</dd><dt>Total</dt><dd><strong>"
        + ac.amount_display(record["total_minor"])
        + "</strong></dd></dl>"
        + balance
        + '</section><p class="small">Lajur · ID dokumen '
        + v.h(record["id"])
        + "</p></main></body></html>"
    )
    return UIResult(body=html.encode(), content_type="text/html; charset=utf-8")


def _advance_refund_route(conn: sqlite3.Connection, doc_id: str) -> str:
    # Contract-owned DP keeps its existing contract scope/lifecycle checks.
    for prefix, table, stages in [
        ("/goods-contracts/", "goods_advances", "goods_stages"),
        ("/contracts/", "progress_advances", "progress_stages"),
    ]:
        owner = conn.execute(
            f"SELECT s.contract_id FROM {table} a JOIN {stages} s ON s.id=a.stage_id WHERE a.advance_id=?",  # noqa: S608 — fixed table allowlist above.
            (doc_id,),
        ).fetchone()
        if owner:
            return prefix + owner[0] + "/refund"
    return "/trade/" + doc_id + "/refund-advance"


def _trade_detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, doc_id: str, params: dict[str, str] | None = None
) -> UIResult:
    document = module("trade").get_document(conn, doc_id)
    side, kind = document["side"], document["kind"]
    from .trade_navigation import detail_query, list_context, list_url

    context = list_context(conn, params or {}, side, kind, prefixed=True)
    contact = conn.execute("SELECT name FROM contacts WHERE id=?", (document["contact_id"],)).fetchone()
    goods = conn.execute(
        "SELECT g.id,g.number FROM goods_contracts g WHERE g.order_id=? OR g.order_id=? OR g.id IN(SELECT s.contract_id FROM goods_stage_invoices i JOIN goods_stage_executions e ON e.id=i.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE i.invoice_id=?) OR g.id IN(SELECT s.contract_id FROM goods_advances a JOIN goods_stages s ON s.id=a.stage_id WHERE a.advance_id=?)",
        (doc_id, document.get("source_id"), doc_id, doc_id),
    ).fetchone()
    from . import goods_agreements
    from .goods_guards import _document_contracts

    goods_ids = sorted(_document_contracts(conn, doc_id))
    if not goods and goods_ids:
        goods = conn.execute("SELECT id,number FROM goods_contracts WHERE id=?", (goods_ids[0],)).fetchone()
    goods_open = all(goods_agreements.status(conn, x)["kind"] == "reopen" for x in goods_ids)
    goods_remaining = True
    if goods and kind == "order":
        caps = {
            x["order_line_id"]: x["fulfillment_cap_milli"]
            for x in module("goods_contracts").get(conn, goods["id"])["lines"]
        }
        goods_remaining = any(
            caps.get(x["id"], x["quantity_milli"]) > x.get("converted_quantity_milli", 0)
            for x in document["lines"]
        )
    actions = v.link(list_url(side, kind, context), "← Daftar dokumen", "button secondary")
    actions += v.link("/trade/" + doc_id + "/print", "Dokumen cetak", "button secondary")
    files = module("local_files")
    if files.upload_unavailable(conn):
        actions += '<p class="muted">' + files.UNAVAILABLE_NOTICE + '</p>'
    else:
        actions += v.link(url("/files", trade_document_id=doc_id), "Lampiran", "button secondary")
    if kind == "payment" and (origin := (params or {}).get("origin_invoice")):
        # Treat the query value only as a selector; construct the destination
        # from this payment's already-scoped, recorded allocation instead.
        source = next(
            (x["invoice_id"] for x in document.get("allocations", []) if x["invoice_id"] == origin), None
        )
        if source:
            invoice_context = list_context(conn, params or {}, side, "invoice", prefixed=True)
            target = "/trade/" + source + detail_query(invoice_context)
            if v.can_read(target):
                actions += v.link(target, "← Kembali ke tagihan pembuka", "button secondary")
    contract_form = url("/goods-contracts/new", order_id=doc_id)
    if (
        side == "sale"
        and kind == "order"
        and not goods
        and actor["role"] != "viewer"
        and v.can_read(contract_form)
        and can_write(contract_form)
        and module("goods_contracts").order_eligible(conn, doc_id)
    ):
        actions += action_link(contract_form, "Buat kontrak barang bertahap", actor)
    if document["status"] not in {"void", "cancelled", "rejected"} and goods_open:
        if kind in {"quote", "order", "delivery", "invoice"} and not (goods and kind in {"order", "invoice"}):
            actions += action_link("/trade/" + doc_id + "/edit", "Koreksi dokumen", actor)
        if kind == "invoice":
            if int(document.get("open_minor", 0)) > 0:
                actions += action_link("/trade/" + doc_id + "/payment", "Catat pembayaran", actor)
            actions += action_link("/trade/" + doc_id + "/return", "Retur", actor)
            if int(document.get("open_minor", 0)) > 0:
                actions += action_link("/trade/" + doc_id + "/memo", "Memo penyesuaian", actor)
            if int(document.get("open_minor", 0)) < 0 and hasattr(module("trade"), "create_refund"):
                actions += action_link("/trade/" + doc_id + "/refund", "Pengembalian dana", actor)
        if kind in {"quote", "order", "delivery"} and not (
            goods and (kind == "delivery" or not goods_remaining)
        ):
            actions += action_link(
                url("/trade/" + doc_id + "/convert", **({"target_kind": "delivery"} if goods else {})),
                "Buat pengiriman kontrak" if goods else "Lanjutkan dokumen",
                actor,
            )
        if kind in {"quote", "order"} and not goods:
            actions += action_link("/trade/" + doc_id + "/transition", "Ubah status", actor)
        if kind == "advance" and not goods:
            actions += action_link("/trade/" + doc_id + "/apply", "Alokasikan uang muka", actor)
            actions += action_link(_advance_refund_route(conn, doc_id), "Kembalikan uang muka", actor)
        if document.get("ledger_document_id") and not (goods and kind == "invoice"):
            actions += action_link("/trade/" + doc_id + "/reverse", "Jurnal pembalik", actor)
    if goods:
        actions += v.link(
            "/goods-contracts/" + goods["id"], "Kontrak barang " + goods["number"], "button secondary"
        )
    html = v.page_heading(
        TRADE_SIDES[side].upper() + " / " + TRADE_KINDS[kind].upper(),
        document["number"],
        document["description"],
        actions,
    )
    from .budgets import commitment_warning_notice, warning_notice

    html += warning_notice(conn, document.get("ledger_document_id"))
    if side == "purchase" and kind == "order":
        html += commitment_warning_notice(conn, doc_id)
    html += (
        '<section class="panel document-summary"><div><span class="eyebrow">'
        + v.h(contact["name"] if contact else "Kontak")
        + "</span><h2>"
        + ac.amount_display(document["total_minor"])
        + "</h2>"
        + v.badge(document.get("settlement_status", document["status"]), "mint")
        + "</div><dl>"
    )
    for label, value in [
        ("Tanggal transaksi", document["effective_date"]),
        ("Jatuh tempo", document.get("due_date") or "—"),
        ("Status", document["status"]),
        ("Dibuat UTC", document["created_at"]),
    ]:
        html += "<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>"
    html += "</dl></section>"
    metadata = document.get("metadata", {})
    if isinstance(metadata.get("bank_account"), dict):
        bank_snapshot = metadata["bank_account"]
        html += panel(
            "Rekening saat posting · snapshot",
            ["Kode", "Nama rekening", "Bank"],
            [
                [
                    v.h(bank_snapshot.get("code") or "—"),
                    v.h(bank_snapshot.get("name") or "—"),
                    v.h(bank_snapshot.get("bank_name") or "—"),
                ]
            ],
        )
    elif kind in {"payment", "advance"}:
        html += '<p class="muted">Dokumen lama belum menyimpan snapshot nama rekening. Rekening sumber dapat ditelusuri melalui jurnal; nama tidak ditebak dari pengaturan sekarang.</p>'
    if (
        metadata.get("reference")
        or metadata.get("sales_person")
        or metadata.get("tag_ids")
        or metadata.get("custom_fields")
    ):
        fields = (
            "<dl><dt>Referensi</dt><dd>"
            + v.h(metadata.get("reference") or "—")
            + "</dd><dt>Sales</dt><dd>"
            + v.h(metadata.get("sales_person") or "—")
            + "</dd>"
        )
        tags = {
            x["id"]: x["name"]
            for x in module("configuration").list_records(conn, "tag", include_archived=True)
        }
        fields += (
            "<dt>Tag</dt><dd>"
            + v.h(", ".join(tags.get(tag_id, tag_id) for tag_id in metadata.get("tag_ids", [])) or "—")
            + "</dd>"
        )
        definitions = {
            x["id"]: x["name"]
            for x in module("configuration").list_records(conn, "custom_field", include_archived=True)
        }
        for field_id, value in metadata.get("custom_fields", {}).items():
            fields += "<dt>" + v.h(definitions.get(field_id, field_id)) + "</dt><dd>" + v.h(value) + "</dd>"
        html += '<section class="panel editor"><h2>Referensi & custom field</h2>' + fields + "</dl></section>"
    rows = [
        [
            v.h(x.get("sku", "") + " · " + x.get("product_name", x.get("description", ""))),
            quantity(x["quantity_milli"]),
            ac.amount_display(x["unit_price_minor"]),
            ac.amount_display(x.get("discount_minor", 0)),
            v.h(x.get("commerce_policy", {}).get("tax", {}).get("rate", dec(x.get("tax_basis_points", 0))))
            + "%",
            ac.amount_display(x["total_minor"]),
            ac.amount_display(x.get("cost_minor", 0)),
        ]
        for x in document.get("lines", [])
    ]
    html += panel(
        "Rincian produk", ["Produk", "Kuantitas", "Harga", "Diskon", "Pajak", "Jumlah", "HPP"], rows
    )
    for item in document.get("lines", []):
        snapshot = item.get("bundle_snapshot")
        if not snapshot:
            continue
        title = "Snapshot biaya paket " + item.get("product_name", item["description"])
        html += (
            '<div class="alert info">'
            + v.h(
                "Biaya baris tagihan: "
                + ac.amount_display(item["cost_minor"])
                + ". Snapshot berikut "
                + (
                    "menunjukkan seluruh pengeluaran sumber, termasuk bagian yang mungkin ditagih terpisah."
                    if snapshot.get("allocation_scope") == "original_issue"
                    else "menunjukkan alokasi retur ini."
                )
            )
            + "</div>"
        )
        html += panel(
            title,
            ["Komponen", "Kuantitas sumber", "Biaya sumber"],
            [
                [
                    v.link(
                        "/inventory/" + x["product_id"], x.get("sku", "") + " · " + x.get("product_name", "")
                    ),
                    quantity(x["quantity_milli"]),
                    ac.amount_display(x["cost_minor"]),
                ]
                for x in snapshot.get("allocations", [])
            ],
        )
    html += (
        '<section class="panel editor"><dl><dt>Subtotal</dt><dd>'
        + ac.amount_display(document["subtotal_minor"])
        + "</dd><dt>Pajak</dt><dd>"
        + ac.amount_display(document["tax_minor"])
        + "</dd><dt>Ongkir</dt><dd>"
        + ac.amount_display(document["shipping_minor"])
        + "</dd><dt>Pemotongan</dt><dd>"
        + ac.amount_display(document["withholding_minor"])
        + "</dd>"
    )
    if kind == "invoice":
        html += "<dt>Sisa tagihan</dt><dd>" + ac.amount_display(document.get("open_minor", 0)) + "</dd>"
    if document.get("ledger_document_id"):
        html += (
            "<dt>Jurnal</dt><dd>"
            + v.link(
                "/documents/" + document["ledger_document_id"] + detail_query(context), "Telusuri jurnal →"
            )
            + "</dd>"
        )
    html += "</dl></section>"
    related = document.get("related", [])
    payment_ids = (
        {
            row["payment_id"]
            for row in conn.execute("SELECT payment_id FROM trade_allocations WHERE invoice_id=?", (doc_id,))
        }
        if kind == "invoice"
        else set()
    )

    def related_url(item: dict[str, Any]) -> str:
        target = "/trade/" + str(item["id"])
        if item["id"] in payment_ids and item.get("kind") == "payment":
            candidate = url(target, origin_invoice=doc_id, **{"ctx_" + k: v for k, v in context.items()})
            if v.can_read(candidate):
                return candidate
        return target

    html += panel(
        "Dokumen terkait",
        ["Dokumen", "Jenis", "Tanggal", "Nominal"],
        [
            [
                v.link(related_url(x), str(x.get("number", x["id"]))),
                v.h(x.get("kind", x.get("relation", ""))),
                v.h(x.get("effective_date", "")),
                ac.amount_display(int(x.get("total_minor", x.get("amount_minor", 0)))),
            ]
            for x in related
        ],
    )
    allocations = document.get("allocations", [])
    if allocations:
        html += panel(
            "Alokasi pembayaran",
            ["Pembayaran", "Tagihan", "Nominal"],
            [
                [
                    v.link("/trade/" + str(x["payment_id"]), str(x.get("payment_number", x["payment_id"]))),
                    v.link("/trade/" + str(x["invoice_id"]), str(x.get("invoice_number", x["invoice_id"]))),
                    ac.amount_display(x["amount_minor"]),
                ]
                for x in allocations
            ],
        )
    return UIResult("Detail perdagangan", html, TRADE_SIDES[side])


def _trade_input_lines(values: dict[str, Any]) -> list[dict[str, str]]:
    columns = values.get("_columns", {})
    if columns:
        names = ["product_id", "quantity", "price", "discount", "tax_rate", "account_id"]
        count = len(columns.get("line_product_id", []))
        if any(len(columns.get("line_" + name, [])) != count for name in names):
            raise ac.ValidationError("Jumlah kolom baris produk tidak sesuai.")
        if "line_tax_id" in columns and len(columns["line_tax_id"]) != count:
            raise ac.ValidationError("Jumlah pilihan pajak baris tidak sesuai.")
        return [
            {
                "tax_id": str(columns.get("line_tax_id", [""] * count)[index]),
                **{
                    name: str(columns["line_" + name][index])
                    or ("0" if name in {"discount", "tax_rate"} else "")
                    for name in names
                },
            }
            for index in range(count)
        ]
    return list(values.get("lines") or [])


def _trade_policy_inputs(
    conn: sqlite3.Connection,
    side: str,
    kind: str,
    data: dict[str, Any],
    rules: dict[str, Any],
    *,
    include_terms: bool = True,
) -> str:
    configuration = module("configuration")
    legacy = [
        record["attributes"]
        for record in configuration.list_records(conn, "business_rule")
        if record["attributes"]["entity"] == side
    ]
    fields = _configuration_inputs(conn, "purchase" if side == "purchase" else kind, data, common=False)
    if (
        rules["show_reference"]
        or rules["require_reference"]
        or any(rule["require_reference"] for rule in legacy)
        or data.get("reference")
    ):
        fields += (
            area("Referensi", "reference", data, required=rules["require_reference"])
            if rules["multiline_reference"]
            else entry("Referensi", "reference", data, required=rules["require_reference"])
        )
    fields += entry("Sales Person", "sales_person", data, required=bool(rules.get("require_sales")))
    if include_terms:
        fields += choose(
            "Termin pembayaran (opsional)",
            "term_id",
            [(x["id"], x["name"]) for x in configuration.list_records(conn, "term")],
            data,
            required=False,
        )
    if (
        rules["show_tag"]
        or rules["require_tag"]
        or any(rule["require_tag"] for rule in legacy)
        or data.get("tag_ids")
    ):
        tags = configuration.list_records(conn, "tag")
        if tags:
            fields += "<fieldset><legend>Tag transaksi</legend>"
            for tag in tags:
                checked = tag["id"] in (data.get("tag_ids") or []) or data.get("tag_" + tag["id"])
                fields += (
                    '<label><input type="checkbox" name="tag_'
                    + v.h(tag["id"])
                    + '" value="1"'
                    + (" checked" if checked else "")
                    + ">"
                    + v.h(tag["name"])
                    + "</label>"
                )
            fields += "</fieldset>"
    return fields


def _trade_form(
    conn: sqlite3.Connection,
    csrf: str,
    path: str,
    data: dict[str, Any],
    error: str = "",
    doc_id: str | None = None,
) -> UIResult:
    today = date.today().isoformat()
    trade = module("trade")
    document: dict[str, Any] = trade.get_document(conn, doc_id) if doc_id else {}
    editing = path.endswith("/edit")
    if editing and not data.get("lines"):
        defaults = {
            "side": document["side"],
            "kind": document["kind"],
            "date": document["effective_date"],
            "due_date": document.get("due_date") or document["effective_date"],
            "contact_id": document["contact_id"],
            "description": document["description"],
            "shipping": dec(document["shipping_minor"]),
            "withholding": dec(document["withholding_minor"]),
            "warehouse_id": document["lines"][0].get("warehouse_id") if document["lines"] else "",
            **document.get("metadata", {}),
            "lines": [
                {
                    "product_id": x["product_id"],
                    "quantity": quantity(x["quantity_milli"]),
                    "price": dec(x["unit_price_minor"]),
                    "discount": dec(x["discount_minor"]),
                    "tax_rate": "0"
                    if x.get("commerce_policy", {}).get("tax")
                    else dec(x["tax_basis_points"]),
                    "tax_id": x.get("commerce_policy", {})
                    .get("tax", {})
                    .get("configuration", {})
                    .get("id", ""),
                    "account_id": x["account_id"],
                }
                for x in document["lines"]
            ],
        }
        data = {**defaults, **data}
    side = document["side"] if document else str(data.get("side", "purchase"))
    kind = str(data.get("kind", "invoice"))
    if side not in TRADE_SIDES or kind not in TRADE_KINDS:
        raise ac.ValidationError("Pilih jenis perdagangan yang tersedia.")
    policy = module("business_policy").settings(conn, side)
    rules = policy["values"]
    title = "Buat " + TRADE_KINDS[kind].lower() + " " + TRADE_SIDES[side].lower()
    # Standalone payment/advance routes own their list destination. Never use
    # a caller-provided return URL or default these forms to the invoice list.
    cancel_kind = {"/trade/payment": "payment", "/trade/advance": "advance"}.get(path, kind)
    cancel = "/trade/" + doc_id if doc_id else url("/trade", side=side, kind=cancel_kind)
    fields = '<div class="form-grid">'
    submit = "Simpan dokumen"
    if path == "/trade/new" or editing:
        if editing:
            title = "Koreksi " + document["number"]
        fields += f'<input type="hidden" name="side" value="{v.h(side)}"><input type="hidden" name="kind" value="{v.h(kind)}">'
        fields += choose(
            "Pelanggan" if side == "sale" else "Vendor",
            "contact_id",
            options(conn, "contacts", "WHERE kind=?", ("customer" if side == "sale" else "vendor",)),
            data,
        )
        fields += entry("Tanggal transaksi", "date", data, today, "date")
        if rules["show_due_date"] or editing:
            fields += entry("Jatuh tempo", "due_date", data, today, "date")
        if rules["show_warehouse"] or editing:
            fields += choose(
                "Gudang (untuk produk stok)",
                "warehouse_id",
                options(conn, "warehouses"),
                data,
                required=False,
            )
        if rules["show_description"] or editing:
            fields += entry("Keterangan", "description", data)
        fields += _trade_policy_inputs(conn, side, kind, data, rules)
        fields += choose(
            "Harga satuan termasuk pajak",
            "tax_inclusive",
            [("false", "Tidak — pajak ditambahkan"), ("true", "Ya — pajak dipisahkan dari harga")],
            {
                "tax_inclusive": str(
                    data.get(
                        "tax_inclusive",
                        document.get("metadata", {}).get("tax_inclusive", rules["default_tax_inclusive"]),
                    )
                ).lower()
            },
        )
        policy_choices = module("commerce_policy").choices(conn)
        if side == "sale":
            inherited_commission = document.get("commerce_policy", {}).get("commission_selection", {})
            selection = {
                "commission_id": inherited_commission.get("configuration", {}).get("id", ""),
                "sales_contact_id": inherited_commission.get("beneficiary_contact_id", ""),
                **data,
            }
            fields += choose(
                "Komisi penjualan (opsional)",
                "commission_id",
                [(item["id"], item["name"]) for item in policy_choices["commission"]],
                selection,
                required=False,
            )
            fields += choose(
                "Kontak penerima komisi / sales",
                "sales_contact_id",
                [(item["id"], item["name"]) for item in policy_choices["sales_contacts"]],
                selection,
                required=False,
            )
        if editing:
            fields += entry("Alasan koreksi", "reason", data) + entry(
                "Tanggal pembalik (untuk posted)", "reversal_date", data, today, "date"
            )
        if rules["show_shipping"] or editing:
            fields += entry("Ongkir (IDR)", "shipping", data, "0", "number")
        if rules["show_withholding"] or editing:
            fields += entry("Pajak dipotong (IDR)", "withholding", data, "0", "number")
        fields += '</div><div class="line-editor" data-line-editor><div data-rows>'
        lines = data.get("lines") or [{}]
        tax_choices = []
        for tax in policy_choices["tax"]:
            attributes = tax["attributes"]
            if attributes["scope"] not in {side, "both"}:
                continue
            mapping = attributes.get(
                "output_account_id" if side == "sale" else "input_account_id"
            ) or attributes.get("account_id")
            try:
                module("configuration").tax_account(
                    conn, str(mapping or ""), "liability" if side == "sale" else "asset"
                )
            except ac.ValidationError:
                continue
            tax_choices.append((tax["id"], tax["name"] + " · " + attributes["rate"] + "%"))
        for line in lines:
            from .product_lookup import selection as product_selection

            fields += '<div class="line-row trade-line">' + product_selection(
                conn,
                "Produk",
                "line_product_id",
                options(conn, "products"),
                str(line.get("product_id", "")),
                text_scope=side,
            )
            fields += entry(
                "Kuantitas",
                "line_quantity",
                {"line_quantity": line.get("quantity", "1")},
                type_="number",
                extra='min="0.001" step="0.001"',
            )
            fields += entry(
                "Harga satuan (IDR)",
                "line_price",
                {"line_price": line.get("price", "")},
                type_="number",
                extra='min="0" step="0.01"' + (" readonly" if rules["lock_price"] else ""),
            )
            fields += entry(
                "Diskon baris (IDR)",
                "line_discount",
                {"line_discount": line.get("discount", "0")},
                type_="number",
                required=False,
            )
            tax_fields = entry(
                "Tarif manual (%) — isi 0 bila memilih pajak",
                "line_tax_rate",
                {"line_tax_rate": line.get("tax_rate", "0")},
                type_="number",
                required=False,
            )
            tax_fields += choose(
                "Pajak konfigurasi (opsional)",
                "line_tax_id",
                tax_choices,
                {"line_tax_id": line.get("tax_id", "")},
                required=False,
            )
            fields += (
                tax_fields
                if rules["show_tax"] or rules.get("require_tax") or editing
                else '<input type="hidden" name="line_tax_rate" value="'
                + v.h(line.get("tax_rate", "0"))
                + '"><input type="hidden" name="line_tax_id" value="'
                + v.h(line.get("tax_id", ""))
                + '">'
            )
            fields += choose(
                "Akun beban jasa (pembelian)",
                "line_account_id",
                v.account_options(conn, "expense"),
                {"line_account_id": line.get("account_id", "")},
                required=False,
            )
            fields += '<button class="remove-line" type="button" aria-label="Hapus baris">×</button></div>'
        fields += (
            '</div><button class="button secondary" type="button" data-add-line>+ Tambah baris</button></div>'
        )
        prices = []
        for row in conn.execute("SELECT id,price_minor FROM products"):
            value = row["price_minor"]
            if side == "purchase":
                saved_default = default_purchase_minor(
                    module("configuration").get_master(conn, "products", row["id"])["metadata"]
                )
                if saved_default is not None:
                    value = saved_default
            prices.append({"id": row["id"], "price_minor": value})
        fields += (
            '<div id="product-prices" hidden '
            + " ".join(f'data-p-{v.h(x["id"])}="{dec(x["price_minor"])}"' for x in prices)
            + "></div>"
        )
        fields += '<p class="muted">Penawaran/pemesanan tidak memposting jurnal. Pengiriman dan tagihan memiliki otoritas stok yang ditautkan agar konversi tidak menggandakan mutasi.</p>'
        return form(
            title,
            "Jumlah uang dihitung presisi di server; invoice, penerimaan dan retur saling tertaut.",
            csrf,
            path,
            fields,
            data,
            cancel,
            "Simpan & lanjutkan",
            error,
            focus_error=True,
        )
    if path == "/trade/advance":
        title, submit = "Uang muka " + TRADE_SIDES[side].lower(), "Posting uang muka"
        fields += f'<input type="hidden" name="side" value="{v.h(side)}">'
        fields += choose(
            "Kontak",
            "contact_id",
            options(conn, "contacts", "WHERE kind=?", ("customer" if side == "sale" else "vendor",)),
            data,
        )
        fields += choose(
            "Rekening kas / bank",
            "bank_account_id",
            _bank_options(conn),
            data,
            ac.system_account(conn, "bank"),
        )
        orders = [
            (x["id"], x["number"] + " · " + x["contact_name"])
            for x in trade.list_documents(conn, side=side, kind="order")
            if x["status"] not in {"cancelled", "rejected"}
        ]
        fields += choose("Pemesanan terkait (opsional)", "source_id", orders, data, required=False)
        fields += (
            entry("Tanggal uang muka", "date", data, today, "date")
            + entry("Nominal (IDR)", "amount", data, "", "number")
            + entry("Keterangan", "description", data)
        )
    elif path.endswith("/apply"):
        title, submit = "Alokasikan uang muka", "Posting alokasi"
        invoice_choices = [
            (x["id"], x["number"] + " · sisa " + ac.amount_display(x.get("open_minor", 0)))
            for x in trade.list_documents(conn, side=side, kind="invoice")
            if x["contact_id"] == document["contact_id"] and x.get("open_minor", 0) > 0
        ]
        fields += choose("Tagihan tujuan", "invoice_id", invoice_choices, data)
        fields += entry("Tanggal alokasi", "date", data, today, "date") + entry(
            "Nominal alokasi (IDR)", "amount", data, "", "number"
        )
    elif path.endswith("/memo"):
        title, submit = "Memo penyesuaian tagihan", "Posting memo"
        fields += (
            entry("Tanggal memo", "date", data, today, "date")
            + entry("Nominal (IDR)", "amount", data, "", "number")
            + entry("Alasan", "reason", data)
        )
    elif path.endswith("/payment") or path == "/trade/payment":
        title = "Pembayaran " + TRADE_SIDES[side].lower()
        fields += f'<input type="hidden" name="side" value="{v.h(side)}">'
        if document:
            contact_id = document["contact_id"]
            fields += f'<input type="hidden" name="contact_id" value="{v.h(contact_id)}">'
            invoices = [document]
        else:
            contact_id = str(data.get("contact_id", ""))
            fields += choose(
                "Kontak",
                "contact_id",
                options(conn, "contacts", "WHERE kind=?", ("customer" if side == "sale" else "vendor",)),
                data,
            )
            invoices = [
                x
                for x in trade.list_documents(conn, side=side, kind="invoice")
                if x.get("open_minor", 0) > 0 and (not contact_id or x["contact_id"] == contact_id)
            ]
        fields += choose(
            "Rekening kas / bank",
            "bank_account_id",
            _bank_options(conn),
            data,
            ac.system_account(conn, "bank"),
        )
        fields += (
            entry("Tanggal pembayaran", "date", data, today, "date")
            + entry("Biaya bank (IDR)", "fee", data, "0", "number")
            + entry("Potongan pelunasan (IDR)", "discount", data, "0", "number")
        )
        fees = module("commerce_policy").choices(conn)["fee"]
        if fees:
            fields += "<fieldset><legend>Biaya konfigurasi (ditambah biaya bank manual)</legend>"
            for fee in fees:
                selected = fee["id"] in (data.get("fee_ids") or []) or data.get("fee_" + fee["id"])
                attributes = fee["attributes"]
                label = (
                    fee["name"]
                    + " · "
                    + attributes["value"]
                    + ("% dari alokasi" if attributes["mode"] == "percentage" else " IDR")
                )
                fields += f'<label><input type="checkbox" name="fee_{v.h(fee["id"])}" value="1" {"checked" if selected else ""}>{v.h(label)}</label>'
            fields += "</fieldset>"
        fields += "</div>"
        allocation_rows = []
        for item in invoices:
            allocation_rows.append(
                [
                    v.h(item["number"]),
                    ac.amount_display(item.get("open_minor", 0)),
                    entry(
                        "Alokasi " + item["number"],
                        "alloc_" + item["id"],
                        data,
                        dec(item.get("open_minor", 0)) if document else "0",
                        "number",
                        extra='min="0" step="0.01"',
                    ),
                ]
            )
        fields += v.table(["Tagihan", "Sisa", "Dialokasikan"], allocation_rows)
        fields += '<p class="muted">Pilih satu kontak lalu isi tagihan milik kontak tersebut. Alokasi gabungan lintas kontak ditolak server.</p>'
        return form(
            title,
            "Pembayaran dapat mencakup beberapa tagihan dari kontak yang sama.",
            csrf,
            path,
            fields,
            data,
            cancel,
            "Posting pembayaran",
            error,
            focus_error=True,
        )
    if path.endswith("/refund-advance"):
        if document["status"] != "posted":
            raise ac.ValidationError("Pilih uang muka aktif untuk refund DP.")
        title, submit = "Kembalikan uang muka", "Posting refund DP"
        used = conn.execute(
            "SELECT COALESCE(SUM(a.amount_minor),0) FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id WHERE a.advance_id=? AND d.status='posted'",
            (doc_id,),
        ).fetchone()[0]
        current = document["total_minor"] - used - trade.advance_refunded(conn, str(doc_id))
        fields += (
            entry("Tanggal refund DP", "date", data, today, "date")
            + entry(
                "Nominal (IDR)",
                "amount",
                data,
                dec(max(0, current)),
                "number",
                extra='min="0.01" step="0.01"',
            )
            + choose(
                "Rekening kas / bank",
                "bank_account_id",
                _bank_options(conn),
                data,
                ac.system_account(conn, "bank"),
            )
            + entry("Alasan refund DP", "reason", data)
            + "</div><p>Saldo DP berdasarkan status aktif: "
            + v.h(ac.amount_display(current))
            + ". Tanggal, alokasi, refund dan pembalik diperiksa ulang saat posting. Refund tidak mengubah invoice, pajak atau pendapatan.</p>"
        )
        return form(title, document["number"], csrf, path, fields, data, cancel, submit, error)
    if path == "/trade/advance" or path.endswith(("/apply", "/memo")):
        return form(
            title,
            (
                "Uang muka tercatat sebagai saldo yang dapat dialokasikan ke tagihan."
                if path == "/trade/advance"
                else "Alokasi dan penyesuaian tetap tertaut ke dokumen sumber serta jurnalnya."
            ),
            csrf,
            path,
            fields + "</div>",
            data,
            cancel,
            submit,
            error,
            focus_error=path == "/trade/advance" or path.endswith("/apply"),
        )
    if path.endswith("/return"):
        title, submit = "Retur " + document["number"], "Posting retur"
        fields += (
            entry("Tanggal retur", "date", data, today, "date")
            + entry("Alasan", "reason", data)
            + entry("Retur ongkir (IDR)", "shipping", data, "0", "number")
        )
        fields += (
            choose("Gudang retur", "warehouse_id", options(conn, "warehouses"), data, required=False)
            + "</div>"
        )
        fields += v.table(
            ["Produk", "Kuantitas asal", "Kuantitas diretur"],
            [
                [
                    v.h(x.get("product_name", x["description"])),
                    quantity(x["quantity_milli"]),
                    entry(
                        "Retur " + x["description"],
                        "return_" + x["id"],
                        data,
                        "0",
                        "number",
                        extra='min="0" step="0.001"',
                    ),
                ]
                for x in document["lines"]
            ],
        )
        return form(
            title,
            "Pajak dan HPP mengikuti nilai historis baris asal; retur berlebih ditolak.",
            csrf,
            path,
            fields,
            data,
            cancel,
            submit,
            error,
        )
    if path.endswith("/refund"):
        title, submit = "Pengembalian dana", "Posting pengembalian"
        fields += entry("Tanggal", "date", data, today, "date") + entry(
            "Nominal (IDR)", "amount", data, dec(abs(document.get("open_minor", 0))), "number"
        )
        fields += choose(
            "Rekening kas / bank",
            "bank_account_id",
            _bank_options(conn),
            data,
            ac.system_account(conn, "bank"),
        )
    elif path.endswith("/convert"):
        title, submit = "Lanjutkan " + document["number"], "Buat dokumen lanjutan"
        targets = [("order", "Pemesanan"), ("delivery", "Pengiriman"), ("invoice", "Tagihan")]
        if document["kind"] == "order":
            targets = targets[1:]
        if document["kind"] == "delivery":
            targets = targets[2:]
        if (
            document["kind"] == "order"
            and conn.execute("SELECT 1 FROM goods_contracts WHERE order_id=?", (document["id"],)).fetchone()
        ):
            targets = [("delivery", "Pengiriman kontrak barang")]
        target = str(data.get("target_kind") or targets[0][0])
        if target not in dict(targets):
            raise ac.ValidationError("Jenis konversi tidak sesuai dokumen sumber.")
        fields += f'<input type="hidden" name="target_kind" value="{v.h(target)}"><p>Tujuan: <strong>{v.h(dict(targets)[target])}</strong></p>'
        fields += entry("Tanggal", "date", data, today, "date") + entry(
            "Jatuh tempo", "due_date", data, today, "date"
        )
        custom_data = {**document.get("metadata", {}), **data}
        fields += (
            _configuration_inputs(
                conn, "purchase" if side == "purchase" else target, custom_data, common=False
            )
            + "</div>"
        )
        if document["kind"] == "order":
            binding = conn.execute(
                "SELECT id FROM goods_contracts WHERE order_id=?", (document["id"],)
            ).fetchone()
            if binding:
                caps = {
                    x["order_line_id"]: x["fulfillment_cap_milli"]
                    for x in module("goods_contracts").get(conn, binding[0])["lines"]
                }
                document = {
                    **document,
                    "lines": [
                        {**x, "quantity_milli": caps.get(x["id"], x["quantity_milli"])}
                        for x in document["lines"]
                    ],
                }
        fields += v.table(
            ["Produk", "Kuantitas tersisa", "Diteruskan"],
            [
                [
                    v.h(x.get("product_name", x["description"])),
                    quantity(x["quantity_milli"] - x.get("converted_quantity_milli", 0)),
                    entry(
                        "Konversi " + x["description"],
                        "convert_" + x["id"],
                        data,
                        quantity(x["quantity_milli"] - x.get("converted_quantity_milli", 0)),
                        "number",
                        extra='min="0" step="0.001"',
                    ),
                ]
                for x in document["lines"]
                if x["quantity_milli"] > x.get("converted_quantity_milli", 0)
            ],
        )
        result = form(
            title,
            "Kuantitas parsial ditautkan ke baris asal; stok, pajak, diskon, ongkir dan pemotongan tidak diposting ganda.",
            csrf,
            path,
            fields,
            data,
            cancel,
            submit,
            error,
            focus_error=True,
        )
        filter_form = (
            '<form class="search-bar" method="get" action="'
            + v.h(path)
            + '">'
            + f'<input type="hidden" name="intent" value="{v.h(data.get("key", ""))}">'
            + choose("Jenis dokumen tujuan", "target_kind", targets, {"target_kind": target})
            + '<button class="button secondary" type="submit">Tampilkan field tujuan</button></form>'
        )
        result.content = filter_form + result.content
        return result
    elif path.endswith("/transition"):
        title, submit = "Status dokumen", "Simpan status"
        fields += choose(
            "Status tujuan",
            "status",
            [("accepted", "Disetujui"), ("rejected", "Ditolak"), ("cancelled", "Dibatalkan")],
            data,
        )
    else:
        title, submit = "Jurnal pembalik " + document["number"], "Posting pembalik"
        fields += entry("Tanggal pembalik", "date", data, today, "date") + entry("Alasan", "reason", data)
    return form(
        title,
        "Dokumen dan jurnal asal dipertahankan; semua tindakan tercatat dalam audit.",
        csrf,
        path,
        fields + "</div>",
        data,
        cancel,
        submit,
        error,
    )


def _schedule_page(conn: sqlite3.Connection, actor: sqlite3.Row, schedule_id: str | None = None) -> UIResult:
    trade = module("trade")
    if not schedule_id:
        html = v.page_heading(
            "PEMBELIAN / BERULANG",
            "Jadwal tagihan pembelian",
            "Jadwal menyimpan template dan jejak setiap kejadian. Jalankan kejadian jatuh tempo secara eksplisit di lingkungan lokal.",
            action_link("/trade/schedules/new", "+ Jadwal baru", actor),
        )
        html += panel(
            "Jadwal lokal",
            ["Nama", "Frekuensi", "Berikutnya", "Terbuat", "Status"],
            [
                [
                    v.link("/trade/schedules/" + x["id"], x["name"]),
                    ("Mingguan" if x["frequency"] == "week" else "Bulanan")
                    + " × "
                    + str(x["interval_count"]),
                    v.h(x["next_due_date"]),
                    v.h(x["runs_completed"]),
                    v.badge("Aktif" if x["active"] else "Jeda / selesai", "mint" if x["active"] else "amber"),
                ]
                for x in trade.list_schedules(conn)
            ],
        )
        return UIResult("Jadwal pembelian", html, "Pembelian")
    record = trade.get_schedule(conn, schedule_id)
    actions = (
        action_link("/trade/schedules/" + schedule_id + "/run", "Jalankan jatuh tempo", actor)
        if record["active"]
        else ""
    )
    actions += action_link("/trade/schedules/" + schedule_id + "/status", "Atur status jadwal", actor)
    html = v.page_heading(
        "PEMBELIAN / JADWAL",
        record["name"],
        ("Mingguan" if record["frequency"] == "week" else "Bulanan")
        + " · interval "
        + str(record["interval_count"]),
        actions,
    )
    html += (
        '<section class="panel editor"><dl><dt>Mulai</dt><dd>'
        + v.h(record["start_date"])
        + "</dd><dt>Berakhir</dt><dd>"
        + v.h(record.get("end_date") or "Tanpa tanggal akhir")
        + "</dd><dt>Batas kejadian</dt><dd>"
        + v.h(record.get("maximum_runs") or "Tanpa batas kejadian")
        + "</dd><dt>Kejadian berikutnya</dt><dd>"
        + v.h(record["next_due_date"])
        + "</dd><dt>Status</dt><dd>"
        + ("Aktif" if record["active"] else "Jeda / selesai")
        + "</dd></dl></section>"
    )
    html += panel(
        "Tagihan yang telah dibuat",
        ["Tanggal kejadian", "Tagihan", "Dibuat UTC"],
        [
            [v.h(x["due_date"]), v.link("/trade/" + x["document_id"], x["number"]), v.h(x["created_at"])]
            for x in record["runs"]
        ],
    )
    return UIResult("Detail jadwal pembelian", html, "Pembelian")


def _schedule_form(
    conn: sqlite3.Connection, csrf: str, path: str, data: dict[str, Any], error: str = ""
) -> UIResult:
    today = date.today().isoformat()
    if path == "/trade/schedules/new":
        template_data = {**data, "side": "purchase", "kind": "invoice"}
        result = _trade_form(conn, csrf, "/trade/new", template_data, error)
        fields = (
            '<section class="panel editor"><h2>Aturan pengulangan</h2><div class="form-grid">'
            + entry("Nama jadwal", "schedule_name", data)
            + choose("Frekuensi", "frequency", [("week", "Minggu"), ("month", "Bulan")], data, "month")
            + entry("Interval", "interval", data, "1", "number", extra='min="1" max="52" step="1"')
            + entry("Tanggal mulai", "start_date", data, today, "date")
            + entry("Tanggal akhir (opsional)", "end_date", data, "", "date", False)
            + entry(
                "Jumlah kejadian (opsional)",
                "count",
                data,
                "",
                "number",
                False,
                extra='min="1" max="10000" step="1"',
            )
            + "</div></section>"
        )
        result.content = (
            result.content.replace('action="/trade/new"', 'action="/trade/schedules/new"', 1)
            .replace("Buat tagihan pembelian", "Jadwal tagihan pembelian", 1)
            .replace('<div class="form-actions">', fields + '<div class="form-actions">', 1)
        )
        result.title = "Jadwal tagihan pembelian"
        return result
    fields = '<div class="form-grid">'
    if path.endswith("/run"):
        title, submit = "Jalankan kejadian jatuh tempo", "Buat tagihan jatuh tempo"
        fields += entry("Jalankan sampai tanggal", "as_of", data, today, "date") + entry(
            "Batas kejadian satu eksekusi",
            "max_runs",
            data,
            "12",
            "number",
            extra='min="1" max="24" step="1"',
        )
    else:
        title, submit = "Atur status jadwal", "Simpan status"
        fields += choose("Status", "active", [("1", "Aktif"), ("0", "Jeda")], data)
    return form(
        title,
        "Kejadian yang sudah dibuat tidak dijalankan ulang. Jadwal penjualan belum diaktifkan karena eligibility sumber belum terbukti.",
        csrf,
        path,
        fields + "</div>",
        data,
        path.rsplit("/", 1)[0],
        submit,
        error,
    )


def _bank_options(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    # Metadata only: sales/purchase users may choose a settlement bank without
    # gaining permission to read balances or unrelated bank transactions.
    controls = ac.subledger_control_accounts(conn)
    return [
        (row["id"], row["code"] + " · " + row["name"])
        for row in conn.execute(
            "SELECT a.id,a.code,a.name FROM accounts a WHERE a.active=1 AND a.kind='asset' AND NOT EXISTS(SELECT 1 FROM master_extensions m WHERE m.entity_kind='accounts' AND m.entity_id=a.id AND m.active=0) AND (a.system_role='bank' OR EXISTS(SELECT 1 FROM bank_accounts b WHERE b.account_id=a.id)) ORDER BY a.code,a.id"
        )
        if row["id"] not in controls
    ]


def _bank_page(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> UIResult:
    banking = module("banking")
    as_of = ac.iso_date(params.get("as_of") or date.today().isoformat())
    params = {**params, "as_of": as_of}
    with transaction(conn):
        page = history.collect_page(banking.account_records(conn, params), params)
    actions = (
        action_link("/bank/new", "+ Tambah rekening", actor)
        + action_link("/bank/cash-documents/new?direction=spend", "Kirim uang", actor)
        + action_link("/bank/cash-documents/new?direction=receive", "Terima uang", actor)
        + action_link("/bank/cash?direction=transfer", "Transfer / input sederhana", actor)
        + v.link("/bank/cash-documents", "Daftar transaksi uang", "button secondary")
    )
    html = v.page_heading(
        "KAS & BANK / REKONSILIASI",
        "Rekening usaha",
        "Saldo buku per "
        + as_of
        + ". Posting bertanggal setelah tanggal ini tidak dihitung; statement tidak memposting jurnal.",
        actions,
    )
    html += history.filters(
        "/bank", params, v.input_field("Saldo per tanggal", "as_of", as_of, "date"), dates=False
    )
    rows = [
        [
            v.h(row["code"]),
            v.link(url("/bank/" + row["id"], as_of=as_of), row["name"]),
            ac.amount_display(row["balance_minor"]),
            v.h(row.get("bank_name") or "Kas / bank lokal"),
        ]
        for row in page.items
    ]
    html += panel("Saldo rekening", ["Kode", "Akun", "Saldo buku per " + as_of, "Bank"], rows)
    html += history.pager("/bank", params, page) + v.link(
        url("/bank/export.csv", **params), "Ekspor seluruh hasil filter", "button secondary"
    )
    return UIResult("Kas & bank", html, "Kas & bank")


def _bank_pager(path: str, params: dict[str, str], section: str, page: history.Page) -> str:
    key = section + "_page"

    def target(number: int) -> str:
        return url(path, **{**params, key: str(number)})

    html = (
        '<nav class="panel-heading" aria-label="Halaman histori '
        + v.h(section)
        + '"><span role="status">Halaman '
        + str(page.number)
        + "/"
        + str(page.pages)
        + " · "
        + str(page.total)
        + " baris</span>"
    )
    if page.number > 1:
        html += v.link(target(1), "Awal", "button secondary") + v.link(
            target(page.number - 1), "← Sebelumnya", "button secondary"
        )
    if page.number < page.pages:
        html += v.link(target(page.number + 1), "Berikutnya →", "button secondary") + v.link(
            target(page.pages), "Akhir", "button secondary"
        )
    return html + "</nav>"


def _bank_detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, account_id: str, params: dict[str, str]
) -> UIResult:
    banking = module("banking")
    as_of = ac.iso_date(params.get("as_of") or date.today().isoformat())
    params = {**params, "as_of": as_of}
    pages = {}
    with transaction(conn):
        account = next((row for row in banking.accounts(conn, as_of) if row["id"] == account_id), None)
        if not account:
            raise LookupError()
        for kind in banking.BANK_HISTORY_COLUMNS:
            pages[kind] = history.collect_page(
                banking.history_records(conn, account_id, kind, params),
                {**params, "page": params.get(kind + "_page", "1")},
            )
    path = "/bank/" + account_id
    actions = (
        action_link(
            url("/bank/cash-documents/new", direction="spend", account_id=account_id), "Kirim uang", actor
        )
        + action_link(
            url("/bank/cash-documents/new", direction="receive", account_id=account_id), "Terima uang", actor
        )
        + action_link(
            url("/bank/cash", direction="transfer", account_id=account_id),
            "Transfer / input sederhana",
            actor,
        )
        + action_link(path + "/statement", "+ Baris statement", actor)
        + action_link(path + "/import", "Impor CSV sintetis", actor)
        + action_link(path + "/reconcile", "Cocokkan transaksi", actor)
        + v.link(path + "/selections", "Pilihan rekonsiliasi lintas halaman", "button secondary")
    )
    actions += action_link(
        url("/trade/payment", side="sale", bank_account_id=account_id), "Terima pembayaran gabungan", actor
    ) + action_link(
        url("/trade/payment", side="purchase", bank_account_id=account_id), "Bayar gabungan pembelian", actor
    )
    html = v.page_heading(
        "KAS & BANK / REKENING",
        account["name"],
        "Saldo buku per " + as_of + ": " + ac.amount_display(account["balance_minor"]),
        actions,
    )
    extra = (
        v.input_field("Saldo per tanggal", "as_of", as_of, "date")
        + v.select(
            "Status statement / buku",
            "match_state",
            [("all", "Semua"), ("matched", "Dicocokkan"), ("unmatched", "Belum cocok")],
            params.get("match_state", "all"),
        )
        + v.select(
            "Status riwayat rekonsiliasi",
            "reconcile_state",
            [("all", "Semua"), ("active", "Aktif"), ("cancelled", "Dibatalkan")],
            params.get("reconcile_state", "all"),
        )
        + v.select(
            "Status operasi",
            "operation_state",
            [("all", "Semua"), ("posted", "Terposting"), ("void", "Dibalik")],
            params.get("operation_state", "all"),
        )
    )
    html += history.filters(path, params, extra)
    html += '<p class="muted">Dari/Sampai memfilter tanggal transaksi statement, buku dan operasi; riwayat pencocokan memakai tanggal dibuat UTC. Saldo memakai tanggal Saldo per. Status pencocokan dan pembatalan adalah status saat ini, bukan rekonstruksi status historis. Setiap bagian mempunyai pagination sendiri. CSV memuat seluruh hasil filter, bukan hanya halaman terlihat, dan bukan template impor bank.</p>'
    specs = [
        (
            "statement",
            "Statement bank",
            ["Tanggal", "Referensi", "Nominal", "Status"],
            [
                [
                    v.h(x["effective_date"]),
                    v.h(x["reference"]),
                    ac.amount_display(x["amount_minor"]),
                    v.badge(
                        "Dicocokkan" if x["matched"] else "Belum cocok", "mint" if x["matched"] else "amber"
                    ),
                ]
                for x in pages["statement"].items
            ],
        ),
        (
            "journal",
            "Transaksi buku",
            ["Tanggal", "Dokumen", "Nominal", "Status"],
            [
                [
                    v.h(x["effective_date"]),
                    v.link("/documents/" + x["document_id"], x["number"])
                    if v.can_read("/documents/" + x["document_id"])
                    else v.h(x["number"]),
                    ac.amount_display(x["amount_minor"]),
                    v.badge("Dokumen dibalik", "amber")
                    if x["status"] == "void"
                    else v.badge(
                        "Dicocokkan" if x["matched"] else "Belum cocok", "mint" if x["matched"] else "amber"
                    ),
                ]
                for x in pages["journal"].items
            ],
        ),
        (
            "match",
            "Riwayat pencocokan",
            ["Dibuat UTC", "Jumlah", "Status", "Aksi"],
            [
                [
                    v.h(x["created_at"]),
                    ac.amount_display(x["amount_minor"]),
                    v.badge("Aktif" if x["active"] else "Dibatalkan"),
                    action_link(path + "/unreconcile/" + x["id"], "Batalkan pencocokan", actor)
                    if x["active"]
                    else "Riwayat dipertahankan",
                ]
                for x in pages["match"].items
            ],
        ),
        (
            "operation",
            "Operasi kas / bank",
            ["Tanggal", "Dokumen", "Jenis", "Nominal", "Status"],
            [
                [
                    v.h(x["effective_date"]),
                    v.link(
                        (
                            "/bank/cash-documents/"
                            if x.get("operation_family") == "multiline"
                            else "/bank/operations/"
                        )
                        + x["id"],
                        x["number"],
                    ),
                    v.h(x["direction"]),
                    ac.amount_display(x["amount_minor"]),
                    v.badge(x["status"]),
                ]
                for x in pages["operation"].items
            ],
        ),
    ]
    for kind, title, headings, rows in specs:
        html += panel(
            title,
            headings,
            rows,
            v.link(url(path + "/export.csv", **{**params, "section": kind}), "Ekspor seluruh hasil filter"),
        )
        html += _bank_pager(path, params, kind, pages[kind])
    return UIResult("Detail rekening", html, "Kas & bank")


def _bank_form(
    conn: sqlite3.Connection,
    csrf: str,
    path: str,
    data: dict[str, Any],
    account_id: str | None = None,
    error: str = "",
) -> UIResult:
    today = date.today().isoformat()
    cancel = "/bank/" + account_id if account_id else "/bank"
    fields = '<div class="form-grid">'
    if path == "/bank/new":
        title, submit = "Tambah rekening lokal", "Simpan rekening"
        fields += (
            entry("Kode akun", "code", data)
            + entry("Nama rekening", "name", data)
            + entry("Nama bank (opsional)", "bank_name", data, required=False)
        )
    elif path == "/bank/cash":
        title, submit = "Transaksi kas / bank", "Posting transaksi"
        fields += choose(
            "Jenis transaksi",
            "direction",
            [("receive", "Terima dana"), ("spend", "Kirim dana"), ("transfer", "Transfer antar rekening")],
            data,
            "receive",
        )
        fields += choose("Rekening utama", "account_id", _bank_options(conn), data)
        fields += choose("Akun lawan / rekening tujuan", "counter_account_id", v.account_options(conn), data)
        fields += entry("Tanggal transaksi", "date", data, today, "date") + entry(
            "Nominal (IDR)", "amount", data, "", "number"
        )
        fields += choose(
            "Kontak (opsional)", "contact_id", options(conn, "contacts"), data, required=False
        ) + entry("Keterangan", "description", data)
        fields += '</div><p class="muted">Transfer mensyaratkan kedua akun merupakan rekening yang terdaftar. Tidak ada instruksi pembayaran dikirim ke bank.</p>'
        return form(
            title,
            "Transaksi membukukan jurnal lokal dan dapat dibalik; tidak terhubung ke layanan bank.",
            csrf,
            path,
            fields,
            data,
            cancel,
            submit,
            error,
        )
    elif path.endswith("/statement"):
        title, submit = "Catat baris statement", "Simpan statement"
        fields += (
            entry("Tanggal bank", "date", data, today, "date")
            + entry("Nominal signed (IDR)", "amount", data, "", "number")
            + entry("Referensi", "reference", data)
            + entry("ID sumber sintetis (opsional)", "source_id", data, required=False)
        )
        fields += '</div><p class="muted">Nominal positif untuk uang masuk, negatif untuk uang keluar. Baris statement tidak memposting jurnal baru.</p>'
        return form(
            title,
            "Data sintetis saja. Statement dan buku dipisahkan sampai dicocokkan.",
            csrf,
            path,
            fields,
            data,
            cancel,
            submit,
            error,
        )
    elif path.endswith("/import"):
        title, submit = "Impor statement sintetis", "Impor CSV"
        fields += "</div>" + area(
            "CSV statement",
            "content",
            data,
            "source_id,date,amount,reference\nBANK-001," + today + ",100.00,Contoh sintetis",
        )
        return form(
            title,
            "Format: source_id,date,amount,reference. Tidak mengakses atau mengunduh rekening bank.",
            csrf,
            path,
            fields,
            data,
            cancel,
            submit,
            error,
        )
    elif path.endswith("/reconcile"):
        title, submit = "Cocokkan statement dengan buku", "Simpan pencocokan"
        fields += (
            entry(
                "Toleransi tanggal (hari, maksimum 31)",
                "date_tolerance_days",
                data,
                "3",
                "number",
                extra='min="0" max="31" step="1"',
            )
            + "</div>"
        )
        statements = [
            x for x in module("banking").statement_lines(conn, str(account_id)) if not x.get("matched")
        ]
        journals = [
            x
            for x in module("banking").journal_candidates(conn, str(account_id))
            if not x.get("matched") and x["status"] == "posted"
        ]
        fields += "<h2>Pilih statement bank</h2>" + v.table(
            ["Pilih", "Tanggal", "Referensi", "Nominal"],
            [
                [
                    f'<label><input type="checkbox" name="stmt_{v.h(x["id"])}" value="1" {"checked" if data.get("stmt_" + x["id"]) else ""}>Pilih {v.h(x["reference"])}</label>',
                    v.h(x["effective_date"]),
                    v.h(x["reference"]),
                    ac.amount_display(x["amount_minor"]),
                ]
                for x in statements
            ],
        )
        fields += "<h2>Pilih transaksi buku</h2>" + v.table(
            ["Pilih", "Tanggal", "Dokumen", "Nominal"],
            [
                [
                    f'<label><input type="checkbox" name="journal_{v.h(x["id"])}" value="1" {"checked" if data.get("journal_" + x["id"]) else ""}>Pilih {v.h(x["number"])}</label>',
                    v.h(x.get("effective_date", x.get("date", ""))),
                    v.h(x["number"]),
                    ac.amount_display(x["amount_minor"]),
                ]
                for x in journals
            ],
        )
        fields += '<p class="muted">Boleh mencocokkan beberapa baris sekaligus, maksimal 200 statement dan 200 baris buku per pencocokan. Semua kandidat yang belum cocok ditampilkan di form ini; daftar histori dan ekspor tersedia terpisah dengan filter dan pagination. Jumlah signed statement wajib sama dengan jumlah signed buku, akun harus sama, dan setiap baris hanya boleh masuk satu pencocokan aktif.</p>'
        return form(
            title,
            "Periksa kedua sisi sebelum menyimpan; pencocokan tidak menggandakan transaksi.",
            csrf,
            path,
            fields,
            data,
            cancel,
            submit,
            error,
        )
    else:
        title, submit = (
            ("Batalkan pencocokan", "Batalkan pencocokan")
            if "/unreconcile/" in path
            else ("Balikkan transaksi bank", "Posting pembalik")
        )
        if "/unreconcile/" not in path:
            fields += entry("Tanggal pembalik", "date", data, today, "date")
        fields += entry("Alasan", "reason", data)
    return form(
        title,
        "Histori dan alasan perubahan tetap tersimpan dalam audit.",
        csrf,
        path,
        fields + "</div>",
        data,
        cancel,
        submit,
        error,
    )


def _files_page(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> UIResult:
    if module("local_files").upload_unavailable(conn):
        return UIResult("Lampiran", '<p class="muted">' + module("local_files").UNAVAILABLE_NOTICE + '</p>', "Lampiran")
    document_id = (
        params.get("inventory_operation_id")
        or params.get("document_id")
        or params.get("trade_document_id")
        or None
    )
    target_kind = (
        "inventory"
        if params.get("inventory_operation_id")
        else "trade"
        if params.get("trade_document_id")
        else "ledger"
        if document_id
        else None
    )
    records = module("local_files").list_attachments(conn, actor, document_id, target_kind=target_kind)
    upload_url = url("/files/upload", target_id=document_id, target_kind=target_kind or "ledger")
    html = v.page_heading(
        "ARSIP LOKAL / LAMPIRAN",
        "Dokumen pendukung",
        "File disimpan privat di ruang kerja perusahaan, diperiksa jenis/ukuran, dan ditautkan dengan hash ke dokumen.",
        action_link(upload_url, "+ Tambah lampiran", actor),
    )
    if target_kind == "inventory" and document_id:
        html += v.link("/inventory/operations/" + document_id, "Kembali ke mutasi", "button secondary")
    html += panel(
        "Lampiran",
        ["Nama file", "Dokumen", "Ukuran", "Hash SHA256"],
        [
            [
                v.link("/files/" + x["id"] + "/download", x["filename"]),
                v.link(
                    "/inventory/operations/" + x["inventory_operation_id"],
                    "Mutasi " + x["inventory_operation_id"][:8],
                )
                if x.get("inventory_operation_id")
                else v.link(
                    "/trade/" + x["trade_document_id"], x.get("trade_number") or x["trade_document_id"][:8]
                )
                if x.get("trade_document_id")
                else v.link("/documents/" + x["document_id"], x.get("number") or x["document_id"][:8])
                if x.get("document_id")
                else "Arsip sumber",
                v.h(str(x["byte_length"]) + " byte"),
                "<code>" + v.h(x["content_sha256"]) + "</code>",
            ]
            for x in records
        ],
    )
    if document_id is None:
        proofs = conn.execute(
            "SELECT u.id,u.filename,u.byte_length,u.content_sha256,b.id batch_id,b.number FROM adjustment_batch_proofs p JOIN adjustment_uploads u ON u.id=p.upload_id JOIN inventory_adjustment_batches b ON b.id=p.batch_id ORDER BY p.created_at DESC,u.id"
        )
        html += panel(
            "Bukti kelompok penyesuaian",
            ["Berkas", "Kelompok sumber", "Ukuran", "SHA256"],
            [
                [
                    v.link("/inventory/adjustment-batches/uploads/" + x["id"] + "/download", x["filename"]),
                    v.link("/inventory/adjustment-batches/" + x["batch_id"], x["number"]),
                    str(x["byte_length"]) + " byte",
                    "<code>" + v.h(x["content_sha256"]) + "</code>",
                ]
                for x in proofs
            ],
        )
    if document_id is None:
        counts = conn.execute(
            "SELECT u.id,u.filename,u.byte_length,u.content_sha256,s.id stocktake_id,s.number FROM stocktake_proofs p JOIN adjustment_uploads u ON u.id=p.upload_id JOIN inventory_stocktakes s ON s.id=p.stocktake_id ORDER BY p.created_at DESC,u.id"
        )
        html += panel(
            "Bukti perhitungan stok",
            ["Berkas", "Perhitungan sumber", "Ukuran", "SHA256"],
            [
                [
                    v.link("/inventory/adjustment-batches/uploads/" + x["id"] + "/download", x["filename"]),
                    v.link("/inventory/counts/" + x["stocktake_id"], x["number"]),
                    str(x["byte_length"]) + " byte",
                    "<code>" + v.h(x["content_sha256"]) + "</code>",
                ]
                for x in counts
            ],
        )
    return UIResult("Lampiran", html, "Lampiran")


def _files_form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> UIResult:
    target_kind = str(data.get("target_kind", "trade" if data.get("trade_document_id") else "ledger"))
    if target_kind not in {"ledger", "trade", "inventory"}:
        raise ac.ValidationError("Jenis target lampiran tidak tersedia.")
    document_queries = {
        "inventory": "SELECT id,effective_date number,description FROM inventory_operations WHERE state='posted' ORDER BY effective_date DESC,created_at DESC,id",
        "trade": "SELECT id,number,description FROM trade_documents ORDER BY effective_date DESC,created_at DESC",
        "ledger": "SELECT id,number,description FROM documents ORDER BY effective_date DESC,created_at DESC",
    }
    document_options = [
        (x["id"], x["number"] + " · " + x["description"]) for x in conn.execute(document_queries[target_kind])
    ]
    defaults = {
        "target_id": data.get("target_id") or data.get("trade_document_id") or data.get("document_id", ""),
        **data,
    }
    fields = (
        f'<input type="hidden" name="target_kind" value="{v.h(target_kind)}"><div class="form-grid">'
        + choose("Dokumen terkait", "target_id", document_options, defaults)
        + '<label>File lampiran<input type="file" name="attachment" accept=".pdf,.txt,.csv,.png,.jpg,.jpeg,.webp" required></label></div><p class="muted">Maksimum 10 MiB. PDF, teks, CSV, atau gambar inert. HTML, SVG, executable, path traversal dan isi yang tidak cocok dengan jenis file ditolak.</p>'
    )
    if error:
        fields += '<p class="muted">Pilih ulang file setelah memperbaiki kesalahan; browser tidak memulihkan isi input file.</p>'
    result = form(
        "Tambah lampiran lokal",
        "Tidak ada file diunggah ke layanan eksternal.",
        csrf,
        "/files/upload",
        fields,
        data,
        url("/files", inventory_operation_id=defaults.get("target_id"))
        if target_kind == "inventory"
        else "/files",
        "Simpan lampiran",
        error,
        multipart=True,
    )
    filter_form = (
        '<form class="search-bar" method="get" action="/files/upload">'
        + f'<input type="hidden" name="intent" value="{v.h(data.get("key", ""))}">'
        + choose(
            "Jenis dokumen",
            "target_kind",
            [
                ("ledger", "Dokumen jurnal / transaksi dasar"),
                ("trade", "Dokumen perdagangan termasuk penawaran/pesanan"),
                ("inventory", "Mutasi inventori, termasuk tanpa jurnal"),
            ],
            {"target_kind": target_kind},
        )
        + '<button class="button secondary" type="submit">Tampilkan dokumen</button></form>'
    )
    result.content = filter_form + result.content
    return result


def _staging_page(conn: sqlite3.Connection, actor: sqlite3.Row) -> UIResult:
    records = module("staging").list_batches(conn)
    html = v.page_heading(
        "LAB DATA / SINTETIS",
        "Staging & validasi offline",
        "Format milik Lajur untuk menguji arsip, otoritas posting dan rekonsiliasi. Bukan importer Kledo dan bukan izin migrasi nyata.",
        action_link("/staging/new", "+ Batch sintetis", actor),
    )
    html += panel(
        "Batch sumber sintetis",
        ["ID", "Sistem sumber", "Perusahaan sumber", "Otoritas", "Status", "Dibuat UTC"],
        [
            [
                v.link("/staging/" + x["id"], x["id"][:12]),
                v.h(x["source_system"]),
                v.h(x["source_company"]),
                v.h(x["authority"]),
                v.badge(x["status"]),
                v.h(x["created_at"]),
            ]
            for x in records
        ],
    )
    return UIResult("Staging sintetis", html, "Staging sintetis")


def _staging_detail(conn: sqlite3.Connection, actor: sqlite3.Row, batch_id: str) -> UIResult:
    item = module("staging").get_batch(conn, batch_id)
    actions = action_link("/staging/" + batch_id + "/validate", "Validasi batch", actor) + action_link(
        "/staging/" + batch_id + "/import", "Posting batch sintetis", actor
    )
    html = v.page_heading(
        "LAB DATA / BATCH",
        "Batch " + batch_id[:12],
        "Status: " + str(item["status"]) + " · Hanya source_system=synthetic diterima.",
        actions,
    )
    for key, label in [
        ("errors", "Hasil validasi"),
        ("controls", "Kontrol rekonsiliasi"),
        ("records", "Arsip sumber dan mapping"),
    ]:
        html += (
            '<section class="panel editor"><h2>'
            + v.h(label)
            + "</h2><pre>"
            + v.h(json.dumps(item.get(key, []), ensure_ascii=False, indent=2))
            + "</pre></section>"
        )
    return UIResult("Detail batch", html, "Staging sintetis")


def _staging_form(csrf: str, path: str, data: dict[str, Any], error: str = "") -> UIResult:
    if path == "/staging/new":
        today = date.today().isoformat()
        sample = json.dumps(
            {
                "format": "lajur-synthetic-v1",
                "source_system": "synthetic",
                "source_company": "synthetic-local",
                "authority": "historical_ledger",
                "records": [
                    {
                        "entity_type": "journal",
                        "source_id": "J-DEMO-001",
                        "date": today,
                        "description": "Jurnal sintetis untuk pengujian staging",
                        "lines": [
                            {"account_code": "1100", "debit": "100.00", "credit": "0"},
                            {"account_code": "3100", "debit": "0", "credit": "100.00"},
                        ],
                    }
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        fields = (
            '<div class="form-grid">'
            + choose(
                "Format payload",
                "format",
                [("json", "JSON Lajur sintetis v1"), ("csv", "CSV Lajur sintetis")],
                data,
                "json",
            )
            + entry("Perusahaan sumber sintetis", "source_company", data, "synthetic-local")
            + '</div><input type="hidden" name="source_system" value="synthetic">'
            + area("Isi arsip sintetis", "content", data, sample)
        )
        return form(
            "Buat batch sintetis",
            "Payload non-sintetis ditolak. Staging belum memposting jurnal; validasi dan posting dilakukan terpisah.",
            csrf,
            path,
            fields,
            data,
            "/staging",
            "Simpan ke staging",
            error,
        )
    is_import = path.endswith("/import")
    fields = (
        "<p>"
        + (
            "Posting hanya dapat dilanjutkan setelah validasi lulus. ID sumber dan authority mencegah duplikasi histori."
            if is_import
            else "Validasi memeriksa akun, tanggal, debit/kredit, relasi dan duplikasi ID sebelum posting."
        )
        + "</p>"
    )
    return form(
        "Posting batch sintetis" if is_import else "Validasi batch",
        "Tindakan hanya berlaku pada arsip sintetis lokal.",
        csrf,
        path,
        fields,
        data,
        path.rsplit("/", 1)[0],
        "Posting batch sintetis" if is_import else "Jalankan validasi",
        error,
    )


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> UIResult | None:
    """Called after the parent HTTP layer has authenticated and verified CSRF."""
    if not path.startswith(("/inventory", "/warehouses", "/trade", "/assets", "/bank", "/files", "/staging")):
        return None
    if method == "POST":
        require_role(user)
    if result := module("stocktakes_ui").dispatch(conn, path, params, user, csrf, method, values):
        return result
    if result := module("adjustment_batches_ui").dispatch(conn, path, params, user, csrf, method, values):
        return result
    if result := module("inventory_metadata_ui").dispatch(conn, path, params, user, method):
        return result
    if path.startswith("/inventory/materials"):
        from .material_workflow_ui import dispatch as material_dispatch

        if result := material_dispatch(conn, path, params, user, csrf, method, values):
            return result
    return _dispatch(conn, path, params, user, csrf, method, values)


def _dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> UIResult:
    if method == "GET" and path == "/inventory/materials":
        return _materials_page(conn, user)
    if method == "GET" and path == "/inventory/bundles":
        return _bundles_page(conn, user)
    material_issue = re.fullmatch(r"/inventory/materials/([^/]+)/issue", path)
    material_return = re.fullmatch(r"/inventory/materials/([^/]+)/return/([^/]+)", path)
    if path in {"/inventory/materials/new", "/inventory/bundles/new"} or material_issue or material_return:
        request_id = material_issue[1] if material_issue else material_return[1] if material_return else None
        issue_id = material_return[2] if material_return else None
        destination = (
            "/inventory/materials/{id}"
            if path == "/inventory/materials/new"
            else "/inventory/bundles/{id}"
            if path == "/inventory/bundles/new"
            else "/inventory/operations/{id}"
        )
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return (
                _bundle_form(conn, csrf, data)
                if path == "/inventory/bundles/new"
                else _material_form(conn, csrf, path, data, request_id, issue_id)
            )
        data = _clean(values)
        entered = dict(values)
        if not request_id:
            columns = values.get("_columns", {})
            products, quantities = columns.get("line_product_id", []), columns.get("line_quantity", [])
            if len(products) != len(quantities):
                raise ac.ValidationError("Jumlah kolom komponen tidak sesuai.")
            data["lines"] = [
                {"product_id": product, "quantity": amount}
                for product, amount in zip(products, quantities, strict=True)
            ]
            entered["lines"] = data["lines"]
            data["tag_ids"] = [
                name.removeprefix("tag_")
                for name, value in values.items()
                if name.startswith("tag_") and value
            ]
            data = {
                name: value
                for name, value in data.items()
                if name == "tag_ids" or not name.startswith("tag_")
            }
            function = "create_bundle" if path == "/inventory/bundles/new" else "create_material_request"
        elif material_issue:
            function = "issue_materials"
            data["request_id"] = request_id
            data["lines"] = [
                {"request_line_id": name.removeprefix("issued_"), "quantity": str(value)}
                for name, value in values.items()
                if name.startswith("issued_") and str(value).strip() not in {"", "0", "0.000"}
            ]
            data = {name: value for name, value in data.items() if not name.startswith("issued_")}
        else:
            function = "return_materials"
            data["issue_operation_id"] = issue_id
            data["lines"] = [
                {"issue_line_id": name.removeprefix("returned_"), "quantity": str(value)}
                for name, value in values.items()
                if name.startswith("returned_") and str(value).strip() not in {"", "0", "0.000"}
            ]
            data = {name: value for name, value in data.items() if not name.startswith("returned_")}
        try:
            result_id = getattr(module("inventory"), function)(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            problem = (
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Relasi komponen atau material tidak valid."
            )
            return (
                _bundle_form(conn, csrf, entered, problem)
                if path == "/inventory/bundles/new"
                else _material_form(conn, csrf, path, entered, request_id, issue_id, problem)
            )
        return UIResult(redirect=destination.replace("{id}", str(result_id)))
    material_detail = re.fullmatch(r"/inventory/materials/([^/]+)", path)
    if method == "GET" and material_detail:
        return _material_detail(conn, user, material_detail[1])
    bundle_detail = re.fullmatch(r"/inventory/bundles/([^/]+)", path)
    if method == "GET" and bundle_detail:
        return _bundles_page(conn, user, bundle_detail[1])
    if method == "GET" and path == "/trade/schedules":
        return _schedule_page(conn, user)
    schedule_action = re.fullmatch(r"/trade/schedules/([^/]+)/(run|status)", path)
    if path == "/trade/schedules/new" or schedule_action:
        if method == "GET":
            data, result = _intent(conn, path, params, user, "/trade/schedules/{id}")
            if result:
                return result
            return _schedule_form(conn, csrf, path, data)
        data = _clean(values)
        entered = dict(values)
        if path == "/trade/schedules/new":
            template = _editor_metadata(values)
            template["lines"] = _trade_input_lines(values)
            entered["lines"] = template["lines"]
            schedule_fields = {"schedule_name", "frequency", "interval", "start_date", "end_date", "count"}
            template = {name: value for name, value in template.items() if name not in schedule_fields}
            data = {
                "name": values.get("schedule_name", ""),
                "frequency": values.get("frequency", ""),
                "interval": values.get("interval", "1"),
                "start_date": values.get("start_date", ""),
                "end_date": values.get("end_date", ""),
                "count": values.get("count", ""),
                "template": template,
            }
            function = "create_schedule"
        else:
            data["schedule_id"] = schedule_action[1] if schedule_action else ""
            function = (
                "run_schedule" if schedule_action and schedule_action[2] == "run" else "set_schedule_active"
            )
        try:
            result_id = getattr(module("trade"), function)(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _schedule_form(
                conn,
                csrf,
                path,
                entered,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Relasi template jadwal tidak valid.",
            )
        return UIResult(redirect="/trade/schedules/" + str(result_id))
    schedule_detail = re.fullmatch(r"/trade/schedules/([^/]+)", path)
    if method == "GET" and schedule_detail:
        return _schedule_page(conn, user, schedule_detail[1])
    if path == "/inventory/plans/priority":
        from .production_priority_ui import dispatch as priority_dispatch

        return priority_dispatch(conn, user, path, params, csrf, method, values)
    if method == "GET" and path == "/inventory/plans/export.csv":
        from . import production_priority

        return UIResult(
            stream=history.csv_stream(
                conn,
                user,
                "production_plans",
                params,
                production_priority.iter_plans(conn, params),
                [
                    ("id", "ID rencana"),
                    ("priority_position", "Prioritas aktif"),
                    ("name", "Rencana"),
                    ("formula", "Formula"),
                    ("warehouse", "Gudang"),
                    ("planned_date", "Tanggal rencana"),
                    ("target_date", "Target"),
                    ("quantity", "Jumlah"),
                    ("plan_status", "Status"),
                    ("priority_policy", "Kebijakan saat ekspor"),
                    ("priority_revision", "Revisi prioritas"),
                ],
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-production-plans.csv"')],
        )
    if method == "GET" and path in {"/inventory/boms", "/inventory/plans", "/inventory/conversions"}:
        return _production_page(conn, user, path, params)
    production_action = re.fullmatch(r"/inventory/plans/([^/]+)/execute", path)
    production_forms = {
        "/inventory/boms/new": ("create_bom", "/inventory/boms/{id}"),
        "/inventory/plans/new": ("create_production_plan", "/inventory/plans/{id}"),
        "/inventory/manufacture": ("manufacture_stock", "/inventory/operations/{id}"),
        "/inventory/conversion": ("convert_products", "/inventory/operations/{id}"),
        "/inventory/transfer-batch": ("transfer_stock_batch", "/inventory/operations/{id}"),
    }
    if path in production_forms or production_action:
        function, destination = production_forms.get(
            path, ("execute_production_plan", "/inventory/operations/{id}")
        )
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return _production_form(conn, csrf, path, data)
        data = _clean(values)
        entered = dict(values)
        if function == "convert_products":
            data["tag_ids"] = [
                name.removeprefix("tag_")
                for name, value in values.items()
                if name.startswith("tag_") and name != "tag_ids" and value
            ]
            data = {
                name: value
                for name, value in data.items()
                if name == "tag_ids" or not name.startswith("tag_")
            }
            entered["tag_ids"] = data["tag_ids"]
        if production_action:
            data["plan_id"] = production_action[1]
        if function in {"create_bom", "transfer_stock_batch"}:
            names = (
                ["product_id", "quantity"]
                if function == "create_bom"
                else ["product_id", "from_warehouse_id", "to_warehouse_id", "quantity"]
            )
            columns = values.get("_columns", {})
            count = len(columns.get("line_product_id", []))
            if any(len(columns.get("line_" + name, [])) != count for name in names):
                raise ac.ValidationError("Jumlah kolom komposisi tidak sesuai.")
            data["lines"] = [
                {name: str(columns["line_" + name][index]) for name in names} for index in range(count)
            ]
            entered["lines"] = data["lines"]
        try:
            result_id = getattr(module("inventory"), function)(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _production_form(
                conn,
                csrf,
                path,
                entered,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Kode atau relasi tidak valid; periksa form.",
            )
        return UIResult(redirect=destination.replace("{id}", str(result_id)))
    production_detail = re.fullmatch(r"/inventory/(boms|plans)/([^/]+)", path)
    if method == "GET" and production_detail:
        return _production_detail(conn, user, production_detail[1], production_detail[2])
    inventory_settings = re.fullmatch(r"/(inventory|warehouses)/([^/]+)/(edit|units)", path)
    if inventory_settings:
        record_id = inventory_settings[2]
        destination = ("/warehouses/" if inventory_settings[1] == "warehouses" else "/inventory/") + record_id
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return _inventory_settings_form(conn, csrf, path, record_id, data)
        data = _clean(values)
        data["warehouse_id" if inventory_settings[1] == "warehouses" else "product_id"] = record_id
        function = (
            "update_warehouse"
            if inventory_settings[1] == "warehouses"
            else "create_unit_conversion"
            if inventory_settings[3] == "units"
            else "update_stock_item"
        )
        try:
            getattr(module("inventory"), function)(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _inventory_settings_form(
                conn,
                csrf,
                path,
                record_id,
                values,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Kode atau relasi tidak valid; periksa form.",
            )
        return UIResult(redirect=destination)
    if method == "GET" and path == "/trade":
        return _trade_page(conn, user, params)
    if method == "GET" and path == "/trade/export":
        return _trade_export(conn, params, user)
    if path == "/trade/bulk":
        destination = url("/trade", side=params.get("side", "purchase"), kind=params.get("kind", "quote"))
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return _bulk_trade_form(conn, csrf, data)
        try:
            filters = json.loads(str(values.get("filters_json", "{}")))
            if not isinstance(filters, dict) or any(not isinstance(value, str) for value in filters.values()):
                raise ac.ValidationError("Filter aksi massal tidak valid.")
            module("master_workflows").bulk_transition(
                conn,
                user,
                {
                    "filters": filters,
                    "document_ids": [
                        name.removeprefix("doc_")
                        for name, value in values.items()
                        if name.startswith("doc_") and value
                    ],
                    "status": values.get("status"),
                },
                str(values.get("key", "")),
            )
        except (ValueError, TypeError, ac.ValidationError) as error:
            return _bulk_trade_form(
                conn,
                csrf,
                values,
                str(error) if isinstance(error, ac.ValidationError) else "Filter aksi massal tidak valid.",
            )
        return UIResult(redirect=url("/trade", **filters))
    printable_trade = re.fullmatch(r"/trade/([^/]+)/print", path)
    if method == "GET" and printable_trade:
        return _trade_print(conn, printable_trade[1])
    trade_action = re.fullmatch(
        r"/trade/([^/]+)/(payment|return|convert|transition|reverse|refund|refund-advance|memo|apply|edit)",
        path,
    )
    if path in {"/trade/new", "/trade/payment", "/trade/advance"} or trade_action:
        doc_id = trade_action[1] if trade_action else None
        if trade_action and trade_action[2] == "refund-advance":
            source = module("trade").get_document(conn, str(doc_id))
            if source["kind"] != "advance":
                raise ac.ValidationError("Pilih uang muka aktif untuk refund DP.")
            target = _advance_refund_route(conn, str(doc_id))
            if target != path:
                if method == "GET":
                    return UIResult(redirect=target)
                raise ac.ValidationError("Gunakan formulir refund DP pada kontrak sumber.")
        destination = "/trade/{id}"
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return _trade_form(conn, csrf, path, data, doc_id=doc_id)
        data = _editor_metadata(values)
        entered = dict(values)
        action = (
            trade_action[2]
            if trade_action
            else "create"
            if path == "/trade/new"
            else "advance"
            if path == "/trade/advance"
            else "payment"
        )
        if action in {"create", "edit"}:
            data["lines"] = _trade_input_lines(values)
            entered["lines"] = data["lines"]
        if action == "edit":
            replacement = {
                name: value for name, value in data.items() if name not in {"reason", "reversal_date"}
            }
            data = {
                "document_id": doc_id,
                "document": replacement,
                "reason": data.get("reason", ""),
                "reversal_date": data.get("reversal_date"),
            }
        if action == "payment":
            if doc_id:
                document = module("trade").get_document(conn, doc_id)
                data.update(side=document["side"], contact_id=document["contact_id"])
            data["allocations"] = [
                {"invoice_id": name.removeprefix("alloc_"), "amount": str(value)}
                for name, value in values.items()
                if name.startswith("alloc_") and str(value).strip() not in {"", "0", "0.00"}
            ]
            data = {name: value for name, value in data.items() if not name.startswith("alloc_")}
        elif action == "return":
            data["invoice_id"] = doc_id
            data["lines"] = [
                {"line_id": name.removeprefix("return_"), "quantity": str(value)}
                for name, value in values.items()
                if name.startswith("return_") and str(value).strip() not in {"", "0", "0.000"}
            ]
            data = {name: value for name, value in data.items() if not name.startswith("return_")}
        elif action in {"refund", "memo"}:
            data["invoice_id"] = doc_id
        elif action == "refund-advance":
            data = {name: values.get(name) for name in ("date", "amount", "reason")}
            data["advance_id"] = doc_id
            if "bank_account_id" in values:
                data["bank_account_id"] = values["bank_account_id"]
        elif action == "apply":
            data["advance_id"] = doc_id
        elif action == "convert":
            data["source_id"] = doc_id
            data["quantities"] = {
                name.removeprefix("convert_"): str(value)
                for name, value in values.items()
                if name.startswith("convert_")
            }
            data = {name: value for name, value in data.items() if not name.startswith("convert_")}
        elif doc_id:
            data["document_id"] = doc_id
        function = {
            "create": "create_document",
            "payment": "create_payment",
            "return": "create_return",
            "convert": "convert_document",
            "transition": "transition_document",
            "reverse": "reverse_document",
            "refund": "create_refund",
            "refund-advance": "refund_advance",
            "advance": "create_advance",
            "memo": "create_memo",
            "apply": "apply_advance",
            "edit": "edit_document",
        }[action]
        try:
            result_id = getattr(module("trade"), function)(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _trade_form(
                conn,
                csrf,
                path,
                entered,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Kode atau relasi tidak valid; periksa form.",
                doc_id,
            )
        return UIResult(redirect="/trade/" + str(result_id))
    match = re.fullmatch(r"/trade/([^/]+)", path)
    if method == "GET" and match:
        return _trade_detail(conn, user, match[1], params)
    if path == "/bank/cash-documents" or path.startswith("/bank/cash-documents/"):
        return module("bank_cash_ui").dispatch(conn, path, params, user, csrf, method, values)
    if method == "GET" and path == "/bank":
        return _bank_page(conn, user, params)
    if method == "GET" and path == "/bank/export.csv":
        banking = module("banking")
        return UIResult(
            stream=history.csv_stream(
                conn,
                user,
                "bank_accounts",
                params,
                banking.account_records(conn, params),
                [(x, x) for x in ("id", "code", "name", "bank_name", "as_of", "balance_minor")],
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-bank-accounts.csv"')],
        )
    bank_export = re.fullmatch(r"/bank/([^/]+)/export\.csv", path)
    if method == "GET" and bank_export:
        banking = module("banking")
        kind = params.get("section", "statement")
        if kind not in banking.BANK_HISTORY_COLUMNS:
            raise ac.ValidationError("Jenis histori bank tidak tersedia.")
        return UIResult(
            stream=history.csv_stream(
                conn,
                user,
                "bank_" + kind,
                params,
                banking.history_records(conn, bank_export[1], kind, params),
                banking.BANK_HISTORY_COLUMNS[kind],
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-bank-' + kind + '.csv"')],
        )
    bank_action = re.fullmatch(r"/bank/([^/]+)/(statement|import|reconcile)", path)
    unmatch = re.fullmatch(r"/bank/([^/]+)/unreconcile/([^/]+)", path)
    bank_reverse = re.fullmatch(r"/bank/operations/([^/]+)/reverse", path)
    if path in {"/bank/new", "/bank/cash"} or bank_action or unmatch or bank_reverse:
        account_id = bank_action[1] if bank_action else unmatch[1] if unmatch else None
        destination = (
            "/bank/{id}"
            if path == "/bank/new"
            else "/bank/operations/{id}"
            if path == "/bank/cash"
            else "/bank/" + account_id
            if account_id
            else "/bank"
        )
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return _bank_form(conn, csrf, path, data, account_id)
        data = _clean(values)
        if account_id:
            data["account_id"] = account_id
        function = (
            "create_bank_account"
            if path == "/bank/new"
            else "record_cash"
            if path == "/bank/cash"
            else "add_statement"
            if bank_action and bank_action[2] == "statement"
            else "import_statement_csv"
            if bank_action and bank_action[2] == "import"
            else "reconcile"
            if bank_action
            else "unreconcile"
            if unmatch
            else "reverse_cash"
        )
        if unmatch:
            data["match_id"] = unmatch[2]
        if bank_reverse:
            data["operation_id"] = bank_reverse[1]
        if function == "reconcile":
            data = {name: value for name, value in data.items() if not name.startswith(("stmt_", "journal_"))}
            data["statement_ids"] = [
                name.removeprefix("stmt_")
                for name, value in values.items()
                if name.startswith("stmt_") and value
            ]
            data["journal_line_ids"] = [
                name.removeprefix("journal_")
                for name, value in values.items()
                if name.startswith("journal_") and value
            ]
        try:
            result_id = getattr(module("banking"), function)(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _bank_form(
                conn,
                csrf,
                path,
                values,
                account_id,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Kode atau relasi tidak valid; periksa form.",
            )
        return UIResult(redirect=destination.replace("{id}", str(result_id)))
    match = re.fullmatch(r"/bank/operations/([^/]+)", path)
    if method == "GET" and match:
        operation = conn.execute(
            "SELECT b.*,d.number,d.effective_date,d.status,d.description FROM bank_operations b JOIN documents d ON d.id=b.document_id WHERE b.id=?",
            (match[1],),
        ).fetchone()
        if not operation:
            raise LookupError()
        html = v.page_heading(
            "KAS / TRANSAKSI",
            operation["number"],
            operation["description"],
            action_link(path + "/reverse", "Posting pembalik", user)
            if operation["status"] == "posted"
            else "",
        )
        html += (
            '<section class="panel editor"><dl><dt>Tanggal</dt><dd>'
            + v.h(operation["effective_date"])
            + "</dd><dt>Jenis</dt><dd>"
            + v.h(operation["direction"])
            + "</dd><dt>Nominal</dt><dd>"
            + ac.amount_display(operation["amount_minor"])
            + "</dd><dt>Jurnal</dt><dd>"
            + (
                v.link("/documents/" + operation["document_id"], "Telusuri jurnal →")
                if v.can_read("/documents/" + operation["document_id"])
                else "Dokumen buku utama memerlukan izin baca tambahan."
            )
            + "</dd></dl></section>"
        )
        return UIResult("Transaksi bank", html, "Kas & bank")
    match = re.fullmatch(r"/bank/([^/]+)", path)
    if method == "GET" and match:
        return _bank_detail(conn, user, match[1], params)
    if method == "GET" and path == "/files":
        return _files_page(conn, user, params)
    if path == "/files/upload":
        if not isinstance(conn,sqlite3.Connection):
            from .shared_ledger_scoped import SharedLedgerConnection
            if isinstance(conn,SharedLedgerConnection):
                # Hold both entry and action until file/DB rollback is safe.
                return UIResult(status='503 Service Unavailable',content='Unggah lampiran belum tersedia pada penyimpanan ini.')
        if method == "GET":
            data, result = _intent(conn, path, params, user, "/files")
            if result:
                return result
            return _files_form(conn, csrf, data)
        try:
            uploads = values.get("_files") or []
            if len(uploads) != 1:
                raise ac.ValidationError("Pilih satu file lampiran.")
            upload = uploads[0]
            target_kind = str(values.get("target_kind", "ledger"))
            if target_kind not in {"ledger", "trade", "inventory"}:
                raise ac.ValidationError("Jenis target lampiran tidak valid.")
            target_id = str(values.get("target_id") or values.get("document_id", ""))
            function = (
                module("local_files").attach_trade_document
                if target_kind == "trade"
                else module("local_files").attach_inventory_operation
                if target_kind == "inventory"
                else module("local_files").attach_document
            )
            function(
                conn,
                user,
                target_id,
                str(upload.get("filename", "")),
                upload.get("content", b""),
                str(values.get("key", "")),
            )
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _files_form(
                conn,
                csrf,
                values,
                str(error) if isinstance(error, ac.ValidationError) else "Relasi lampiran tidak valid.",
            )
        return UIResult(
            redirect=url("/files", inventory_operation_id=target_id)
            if target_kind == "inventory"
            else "/files"
        )
    match = re.fullmatch(r"/files/([^/]+)/download", path)
    if method == "GET" and match:
        root = None
        if not isinstance(conn,sqlite3.Connection):
            from .shared_ledger_scoped import SharedLedgerConnection,SharedLedgerDenied
            if isinstance(conn,SharedLedgerConnection):
                try:root=conn.attachment_root()
                except SharedLedgerDenied:
                    return UIResult(status='503 Service Unavailable',content='Penyimpanan lampiran belum tersedia.')
        metadata, content = module("local_files").read_attachment(conn, user, match[1], storage_root=root)
        return UIResult(
            body=content,
            content_type=metadata["content_type"],
            headers=[("Content-Disposition", metadata["content_disposition"])],
        )
    if method == "GET" and path == "/staging":
        return _staging_page(conn, user)
    stage_action = re.fullmatch(r"/staging/([^/]+)/(validate|import)", path)
    if path == "/staging/new" or stage_action:
        destination = "/staging/" + stage_action[1] if stage_action else "/staging/{id}"
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return _staging_form(csrf, path, data)
        data = _clean(values)
        if stage_action:
            data["batch_id"] = stage_action[1]
        function = (
            "stage_batch"
            if path == "/staging/new"
            else "validate_batch"
            if stage_action and stage_action[2] == "validate"
            else "import_batch"
        )
        try:
            result_id = getattr(module("staging"), function)(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _staging_form(
                csrf,
                path,
                values,
                str(error) if isinstance(error, ac.ValidationError) else "ID sumber atau relasi tidak valid.",
            )
        return UIResult(redirect=destination.replace("{id}", str(result_id)))
    match = re.fullmatch(r"/staging/([^/]+)", path)
    if method == "GET" and match:
        return _staging_detail(conn, user, match[1])
    if method == "GET" and path == "/inventory":
        return _inventory_page(conn, user, params)
    automatic = re.fullmatch(r"/assets/([^/]+)/auto-depreciate", path)
    if automatic:
        if method != "POST":
            return UIResult(status="405 Method Not Allowed", headers=[("Allow", "POST")])
        from . import asset_scheduler

        asset_scheduler.post_occurrence(
            conn,
            user,
            {
                **_clean(values),
                "asset_id": automatic[1],
            },
            str(values.get("key", "")),
        )
        return UIResult(redirect="/assets/" + automatic[1])
    if method == "GET" and path == "/assets":
        return _assets_page(conn, user)
    inventory_forms = {
        "/inventory/new": "create_stock_item",
        "/inventory/adjust": "adjust_stock",
        "/inventory/transfer": "transfer_stock",
        "/warehouses/new": "create_warehouse",
    }
    rack = re.fullmatch(r"/warehouses/([^/]+)/racks", path)
    reverse_inventory = re.fullmatch(r"/inventory/operations/([^/]+)/reverse", path)
    if path in inventory_forms or rack or reverse_inventory:
        destination = (
            "/inventory/{id}"
            if path == "/inventory/new"
            else "/warehouses/{id}"
            if path == "/warehouses/new"
            else "/inventory/operations/{id}"
            if path.startswith("/inventory/")
            else "/warehouses/" + str(rack[1] if rack else "")
        )
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return _inventory_form(conn, csrf, path, data)
        data = _clean(values)
        if path == "/inventory/adjust":
            data = module("inventory_metadata_ui").from_form(data)
        function = inventory_forms.get(path, "create_rack" if rack else "reverse_operation")
        if rack:
            data["warehouse_id"] = rack[1]
        if reverse_inventory:
            data["operation_id"] = reverse_inventory[1]
        try:
            result_id = getattr(module("inventory"), function)(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _inventory_form(
                conn,
                csrf,
                path,
                values,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Kode sudah dipakai atau relasi data tidak valid. Periksa form.",
            )
        return UIResult(redirect=destination.replace("{id}", str(result_id)))
    match = re.fullmatch(r"/warehouses/([^/]+)", path)
    if method == "GET" and match:
        return _warehouse_detail(conn, user, match[1])
    match = re.fullmatch(r"/inventory/operations/([^/]+)", path)
    if method == "GET" and match:
        detail = module("inventory").operation_detail(conn, match[1])
        header = dict(detail.get("operation", detail))
        html = v.page_heading(
            "INVENTORI / MUTASI",
            str(header.get("kind", "Mutasi")),
            str(header.get("description", "")),
            action_link(path + "/reverse", "Balikkan mutasi", user) if not detail.get("reversal") else "",
        )
        html += (
            '<section class="panel editor"><dl><dt>Tanggal</dt><dd>'
            + v.h(header.get("effective_date", ""))
            + "</dd><dt>Status</dt><dd>"
            + v.h(header.get("state", ""))
            + "</dd><dt>Dokumen jurnal</dt><dd>"
            + (
                v.link("/documents/" + str(header["journal_document_id"]), "Buka jurnal →")
                if header.get("journal_document_id")
                else "Transfer nilai antar gudang"
            )
            + "</dd></dl></section>"
        )
        html += panel(
            "Mutasi jumlah & nilai",
            ["Produk", "Gudang", "Arah", "Kuantitas", "Nilai", "Saldo qty", "Saldo nilai"],
            [
                [
                    v.h(x["name"]),
                    v.h(x["warehouse"]),
                    v.h(x["direction"]),
                    quantity(x["quantity_milli"]),
                    ac.amount_display(x["value_minor"]),
                    quantity(x["quantity_after_milli"]),
                    ac.amount_display(x["value_after_minor"]),
                ]
                for x in detail.get("movements", [])
            ],
        )
        html += v.link(url("/files", inventory_operation_id=match[1]), "Lampiran mutasi", "button secondary")
        if header.get("kind") == "conversion":
            snapshot = detail.get("conversion_tags")
            html += '<section class="panel"><h2>Tag konversi saat posting</h2>'
            if snapshot is None:
                html += "<p>Snapshot tag belum tersedia untuk konversi lama ini.</p>"
            else:
                html += (
                    "<p>"
                    + v.h(", ".join(tag["name"] for tag in snapshot["tags"]) or "Tidak ada tag")
                    + "</p>"
                )
                html += (
                    "<p>Revisi kebijakan produk: "
                    + v.h(snapshot["policy_revision"])
                    + ". Tag wajib saat posting: "
                    + ("Ya" if snapshot["required"] else "Tidak")
                    + ".</p>"
                )
            html += "</section>"
        if header.get("kind") == "adjustment":
            html += module("inventory_metadata_ui").detail(detail.get("metadata"))
            if detail.get("batch_id"):
                html += v.link(
                    "/inventory/adjustment-batches/" + detail["batch_id"],
                    "Buka kelompok penyesuaian",
                    "button secondary",
                )
            elif module("inventory_corrections").correction_options(conn, match[1])["can_compensate"]:
                html += action_link(
                    "/inventory/corrections/" + match[1] + "/new", "Koreksi dengan histori", user
                )
        if detail.get("reversal"):
            html += (
                '<section class="panel editor">'
                + v.link("/inventory/operations/" + detail["reversal"]["id"], "Buka mutasi pembalik →")
                + "</section>"
            )
        return UIResult("Detail mutasi", html, "Inventori")
    match = re.fullmatch(r"/inventory/([^/]+)", path)
    if method == "GET" and match:
        return _inventory_detail(conn, user, match[1])
    asset_action = re.fullmatch(r"/assets/([^/]+)/(depreciate|upgrade|dispose)", path)
    if path == "/assets/new" or asset_action:
        asset_id = asset_action[1] if asset_action else None
        destination = "/assets/" + asset_id if asset_id else "/assets/{id}"
        if method == "GET":
            data, result = _intent(conn, path, params, user, destination)
            if result:
                return result
            return _asset_form(conn, csrf, path, data, asset_id)
        data = _clean(values)
        if asset_id:
            data["asset_id"] = asset_id
        function = (
            {"depreciate": "depreciate_asset", "upgrade": "upgrade_asset", "dispose": "dispose_asset"}[
                asset_action[2]
            ]
            if asset_action
            else "register_asset"
        )
        try:
            result_id = getattr(module("fixed_assets"), function)(
                conn, user, data, str(values.get("key", ""))
            )
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _asset_form(
                conn,
                csrf,
                path,
                values,
                asset_id,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Relasi aset tidak valid. Periksa form.",
            )
        return UIResult(redirect=destination.replace("{id}", str(result_id)))
    match = re.fullmatch(r"/assets/([^/]+)", path)
    if method == "GET" and match:
        return _asset_detail(conn, user, match[1])
    raise LookupError()
