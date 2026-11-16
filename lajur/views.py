from __future__ import annotations

import secrets
import sqlite3
from datetime import date
from html import escape
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from . import accounting as ac
from . import history
from .seed import DEMO_EMAIL, DEMO_PASSWORD
from .ui_permissions import can_read, can_write


def h(value: Any) -> str:
    return escape(str(value), quote=True)


def badge(label: str, tone: str = "neutral") -> str:
    return f'<span class="badge {h(tone)}">{h(label)}</span>'


def link(url: str, label: str, cls: str = "") -> str:
    return f'<a class="{h(cls)}" href="{h(url)}">{h(label)}</a>'


def input_field(
    label: str, name: str, value: Any = "", type_: str = "text", extra: str = "", required: bool = True
) -> str:
    return f'<label>{h(label)}<input name="{h(name)}" type="{h(type_)}" value="{h(value)}" {"required" if required else ""} {extra}></label>'


def select(label: str, name: str, options: list[tuple[str, str]], value: str = "") -> str:
    return (
        f'<label>{h(label)}<select name="{h(name)}" aria-label="{h(label)}" required><option value="">Pilih…</option>'
        + "".join(
            f'<option value="{h(key)}" {"selected" if key == value else ""}>{h(title)}</option>'
            for key, title in options
        )
        + "</select></label>"
    )


def hidden(csrf: str, key: str | None = None) -> str:
    return f'<input type="hidden" name="csrf" value="{h(csrf)}"><input type="hidden" name="csrfmiddlewaretoken" value="{h(csrf)}"><input type="hidden" name="key" value="{h(key or secrets.token_urlsafe(24))}">'


def table(headings: list[str], rows: list[list[str]], caption: str = "") -> str:
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    if not rows:
        body = f'<tr><td colspan="{len(headings)}" class="empty">Belum ada data pada pilihan ini.</td></tr>'
    return (
        '<div class="table-wrap"><table>'
        + (f"<caption>{h(caption)}</caption>" if caption else "")
        + "<thead><tr>"
        + "".join(f'<th scope="col">{h(x)}</th>' for x in headings)
        + "</tr></thead><tbody>"
        + body
        + "</tbody></table></div>"
    )


def sidebar_active_url(
    conn: sqlite3.Connection, nav: list[tuple[str, str, str]], path: str, params: dict[str, Any], current: str
) -> str | None:
    """Resolve a single navigation target; unknown or ambiguous routes remain unmarked."""
    targets = {url: label for url, label, _ in nav}
    if path.startswith("/documents/") and path != "/documents/new":
        document_id = path.split("/")[2]
        row = conn.execute("SELECT kind FROM documents WHERE id=?", (document_id,)).fetchone()
        kind = str(row[0]) if row else ""
        path, params = "/documents", {**params, "kind": kind}
    elif path == "/documents/new":
        path, params = "/documents", {"kind": "invoice", **params}
    elif path == "/master/new":
        kind = params.get("kind", "")
        path = "/" + kind if kind in {"accounts", "contacts", "products"} else path
    if path == "/trade" or path.startswith("/trade/"):
        by_current = {"Penjualan": "/trade?side=sale&kind=invoice", "Pembelian": "/trade?side=purchase"}
        segments = path.strip("/").split("/")
        if len(segments) > 1 and segments[1] == "schedules":
            return "/trade?side=purchase"
        if len(segments) > 1 and segments[1] not in {"new", "payment", "advance", "bulk"}:
            # Both detail and action forms derive their side from the authorized
            # company document, never from caller-controlled query parameters.
            row = conn.execute("SELECT side FROM trade_documents WHERE id=?", (segments[1],)).fetchone()
            if row is None:
                return None
            return {"sale": "/trade?side=sale&kind=invoice", "purchase": "/trade?side=purchase"}.get(row[0])
        side = params.get(
            "side", "purchase" if path in {"/trade/new", "/trade/payment", "/trade/advance"} else ""
        )
        if side == "sale":
            return "/trade?side=sale&kind=invoice"
        if side == "purchase":
            return "/trade?side=purchase"
        return by_current.get(current)
    # Exact path and required query fields outrank old controller labels.
    for url in targets:
        parsed = urlsplit(url)
        required = parse_qs(parsed.query)
        if parsed.path == path and all(str(params.get(k, "")) == v[0] for k, v in required.items()):
            return url
    # If a top-level route exists but its discriminator does not match, do not
    # silently choose a different filtered list.
    if any(urlsplit(url).path == path for url in targets):
        return None
    # Child pages have an unambiguous nearest sidebar parent only.
    parents = [
        url
        for url in targets
        if not urlsplit(url).query and urlsplit(url).path != "/" and path.startswith(urlsplit(url).path + "/")
    ]
    if parents:
        return max(parents, key=lambda url: len(urlsplit(url).path))
    # Existing explicit controller labels may identify other child workflows.
    return next((url for url, label in targets.items() if label == current), None)


def layout(
    conn: sqlite3.Connection,
    title: str,
    content: str,
    actor: sqlite3.Row | None,
    csrf: str,
    current: str = "",
    error: str = "",
    notice: str = "",
    focus_error: bool = False,
    request_path: str = "",
    request_params: dict[str, Any] | None = None,
) -> str:
    company = conn.execute("SELECT * FROM company WHERE id=1").fetchone()
    runtime_backend = "PostgreSQL" if conn.__class__.__module__ == "lajur.postgres_store" else "SQLite"
    nav = [
        ("/", "Ringkasan", "01"),
        ("/trade?side=sale&kind=invoice", "Penjualan", "02"),
        ("/documents?kind=invoice", "Histori tagihan", "02"),
        ("/trade?side=purchase", "Pembelian", "03"),
        ("/billing-groups?side=sale", "Tagihan gabungan Lajur", "03"),
        ("/contracts", "Penagihan bertahap", "03"),
        ("/budgets", "Anggaran", "03"),
        ("/approvals", "Approval", "03"),
        ("/inventory", "Inventori & produksi", "04"),
        ("/variants", "Varian produk", "04"),
        ("/quotas", "Kuota gudang", "04"),
        ("/assets", "Aset tetap", "05"),
        ("/bank", "Kas & rekonsiliasi", "06"),
        ("/providers", "Adapter simulasi", "06"),
        ("/commissions", "Komisi penjualan", "02"),
        ("/claims", "Klaim & biaya tertunda", "03"),
        ("/documents?kind=expense", "Biaya", "03"),
        ("/documents?kind=manual", "Jurnal umum", "04"),
        ("/reports", "Laporan", "05"),
        ("/catalog", "Katalog laporan", "05"),
        ("/live-profit", "Laba rugi langsung", "05"),
        ("/periods", "Periode & pembukaan", "06"),
        ("/accounts", "Bagan akun", "06"),
        ("/contacts", "Kontak", "07"),
        ("/products", "Produk", "08"),
        ("/master", "Master lanjutan", "08"),
        ("/settings", "Pengaturan", "09"),
        ("/configuration", "Konfigurasi", "10"),
        ("/notifications", "Notifikasi lokal", "10"),
        ("/templates", "Layout & template", "11"),
        ("/layouts", "Layout laporan & barcode", "11"),
        ("/files", "Lampiran", "12"),
        ("/staging", "Staging sintetis", "13"),
        ("/companies", "Ganti perusahaan", "14"),
        ("/company/users", "Anggota & peran", "15"),
        ("/audit", "Jejak audit", "10"),
        ("/scope", "Cakupan & tahap", "11"),
        ("/help", "Bantuan", "16"),
    ]
    focus = ' tabindex="-1" autofocus id="expense-form-error"' if focus_error else ""
    alerts = (f'<div class="alert error" role="alert"{focus}>{h(error)}</div>' if error else "") + (
        f'<div class="alert success" role="status">{h(notice)}</div>' if notice else ""
    )
    if actor:
        active_url = (
            sidebar_active_url(conn, nav, request_path, request_params or {}, current)
            if request_path
            else None
        )
        nav = [item for item in nav if can_read(item[0])]
        # Keep every existing destination and its permission check; grouping is
        # presentation only. Less frequent destinations remain in Lanjutan.
        groups = [
            (
                "Harian",
                [
                    "/",
                    "/trade?side=sale&kind=invoice",
                    "/trade?side=purchase",
                    "/documents?kind=expense",
                    "/bank",
                ],
            ),
            (
                "Dokumen & kontak",
                [
                    "/contacts",
                    "/documents?kind=invoice",
                    "/billing-groups?side=sale",
                    "/contracts",
                    "/commissions",
                    "/claims",
                ],
            ),
            ("Stok & aset", ["/inventory", "/products", "/variants", "/quotas", "/assets"]),
            (
                "Akuntansi & laporan",
                [
                    "/documents?kind=manual",
                    "/reports",
                    "/catalog",
                    "/live-profit",
                    "/periods",
                    "/accounts",
                    "/budgets",
                    "/approvals",
                ],
            ),
            ("Pengaturan", ["/settings", "/configuration", "/companies", "/company/users"]),
        ]
        labels = {"/": "Beranda", "/bank": "Kas & Bank"}
        by_url = {url: (url, label, icon) for url, label, icon in nav}
        assigned = {url for _, urls in groups for url in urls}
        grouped = [(label, [by_url[url] for url in urls if url in by_url]) for label, urls in groups]
        grouped.append(("Lanjutan", [item for item in nav if item[0] not in assigned]))

        def nav_link(item: tuple[str, str, str]) -> str:
            url, label, _ = item
            active = url == active_url if request_path else current == label
            return (
                f'<a href="{h(url)}" {"aria-current=page" if active else ""}>{h(labels.get(url, label))}</a>'
            )

        def nav_group(label: str, items: list[tuple[str, str, str]]) -> str:
            if not items:
                return ""
            links = "".join(nav_link(item) for item in items)
            if label == "Harian":
                return '<div class="nav-daily"><span class="nav-heading">Harian</span>' + links + "</div>"
            active = any(item[0] == active_url if request_path else current == item[1] for item in items)
            return (
                '<details class="nav-group"'
                + (" open" if active else "")
                + "><summary>"
                + h(label)
                + "</summary><div>"
                + links
                + "</div></details>"
            )

        home = "/" if can_read("/") else nav[0][0] if nav else None
        brand_content = '<span class="mark">L</span> lajur<span class="brand-dot">.</span>'
        brand = (
            '<a class="brand" href="' + h(home) + '">' + brand_content + "</a>"
            if home
            else '<div class="brand">' + brand_content + "</div>"
        )
        navigation = (
            '<details class="mobile-menu" open><summary>Menu <span>'
            + h(next((labels.get(item[0], item[1]) for item in nav if item[0] == active_url), "Navigasi"))
            + '</span></summary><nav aria-label="Navigasi utama">'
            + "".join(nav_group(label, items) for label, items in grouped)
            + "</nav></details>"
            if nav
            else ""
        )
        sidebar = (
            '<aside class="sidebar">'
            + brand
            + '<div class="workspace"><span class="eyebrow">RUANG KERJA LOKAL</span><strong>'
            + h(company["name"])
            + "</strong>"
            + badge("Data sintetis", "mint")
            + "</div>"
            + navigation
            + '<div class="sidebar-foot"><span class="status-dot"></span> Database perusahaan terisolasi<br><small>Lajur lokal · IDR</small></div></aside>'
        )
        header = f'<header class="topbar"><span class="crumb">Pembukuan <span>/</span> {h(title)}</span><div class="identity"><span class="avatar">{h(actor["name"][0])}</span><span>{h(actor["name"])}<small>{h(actor["role"])}</small></span><form method="post" action="/logout">{hidden(csrf)}<button class="text-button" type="submit">Keluar</button></form></div></header>'
        shell = (
            sidebar
            + '<div class="app-main">'
            + header
            + '<main id="main"><div class="environment">LINGKUNGAN UJI <span>Seluruh nama dan angka adalah sintetis. Belum untuk produksi atau migrasi.</span></div>'
            + alerts
            + content
            + f"</main><footer>Lajur · Pembukuan yang dapat ditelusuri <span>Lokal / {runtime_backend} / Tanpa koneksi Kledo</span></footer></div>"
        )
    else:
        shell = '<main class="login-main" id="main">' + alerts + content + "</main>"
    return (
        '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><title>'
        + h(title)
        + ' · Lajur</title><meta name="theme-color" content="#0f4744"><link rel="manifest" href="/static/manifest.webmanifest"><link rel="apple-touch-icon" href="/static/lajur-icon-180.png"><link rel="icon" href="/static/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/static/app.css"><link rel="stylesheet" href="/static/layouts.css"><script src="/static/app.js" defer></script></head><body><a class="skip" href="#main">Lewati ke konten</a>'
        + shell
        + "</body></html>"
    )


def page_heading(kicker: str, title: str, subtitle: str, action: str = "") -> str:
    controls = '<div class="page-actions">' + action + "</div>" if action else ""
    return f'<div class="page-heading"><div><span class="eyebrow">{h(kicker)}</span><h1>{h(title)}</h1><p>{h(subtitle)}</p></div>{controls}</div>'


def login(csrf: str) -> str:
    return (
        '<section class="login-story"><a class="brand" href="/login"><span class="mark">L</span> lajur.</a><span class="eyebrow">CATAT DENGAN TENANG</span><h1>Setiap angka,<br>punya cerita.</h1><p>Satu ruang untuk transaksi, jurnal, dan laporan yang saling terhubung.</p><div class="story-ledger"><div><span>01 / Transaksi</span><b>→</b></div><div><span>02 / Jurnal seimbang</span><b>→</b></div><div><span>03 / Laporan terlacak</span><b>✓</b></div></div><small>Fondasi lokal · Hanya data sintetis</small></section><section class="login-card"><span class="eyebrow">SELAMAT DATANG DI LAJUR</span><h2>Masuk ke ruang kerja</h2><p>Akun dan sesi hanya berlaku di Mac ini.</p><form method="post" action="/login">'
        + hidden(csrf)
        + input_field("Email", "email", type_="email", extra='autocomplete="username" maxlength="254"')
        + input_field(
            "Kata sandi",
            "password",
            type_="password",
            extra='autocomplete="current-password" maxlength="256"',
        )
        + '<button class="button primary wide" type="submit">Masuk ke Lajur <span>→</span></button></form><details class="demo-box"><summary>Akun demo peninjau</summary><p>Akses baca saja, tanpa hak posting atau pengaturan.</p><code>'
        + DEMO_EMAIL
        + "</code><br><code>"
        + DEMO_PASSWORD
        + '</code></details><p class="small">Akun pemilik dibuat acak saat inisialisasi. Lihat petunjuk di README lokal.</p></section>'
    )


def document_rows(
    conn: sqlite3.Connection,
    kind: str | None = None,
    limit: int = 6,
    records: list[dict[str, Any]] | None = None,
) -> list[list[str]]:
    rows = (
        records
        if records is not None
        else conn.execute(
            """SELECT d.*,c.name contact FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id
             WHERE (? IS NULL OR d.kind=?) ORDER BY d.effective_date DESC,d.created_at DESC,d.number DESC LIMIT ?""",
            (kind, kind, limit),
        ).fetchall()
    )
    result = []
    for row in rows:
        paid = ac.paid_amount(conn, row["id"]) if row["kind"] == "invoice" else 0
        status = (
            "Dibatalkan"
            if row["status"] == "void"
            else ("Lunas" if paid == row["total_minor"] else "Sebagian" if paid else "Belum dibayar")
            if row["kind"] == "invoice"
            else "Terposting"
        )
        if row["kind"] == "expense" and "expense_payment_status" in row.keys():
            status = {
                "paid": "Lunas",
                "partial": "Sebagian",
                "unpaid": "Belum dibayar",
                "void": "Dibatalkan",
            }[row["expense_payment_status"]]
        result.append(
            [
                link("/documents/" + row["id"], row["number"], "doc-link"),
                h(row["effective_date"]),
                h(row["contact"] or row["description"]),
                badge(status, "mint" if status in {"Lunas", "Terposting"} else "amber"),
                f'<span class="money">{ac.amount_display(row["total_minor"])}</span>',
            ]
        )
    return result


def dashboard(conn: sqlite3.Connection, actor: sqlite3.Row) -> str:
    today = date.today().isoformat()
    start = today[:7] + "-01"
    tb = ac.trial_balance(conn, start, today)
    from .periods import performance_trial_balance

    performance = performance_trial_balance(conn, start, today)
    bank = ac.system_account(conn, "bank")
    from .contact_controls import control_ids

    ar = control_ids(conn, "sale")
    cash = next(x["closing"] for x in tb if x["id"] == bank)
    receivable = sum(x["closing"] for x in tb if x["id"] in ar)
    revenue = sum(x["credit"] - x["debit"] for x in performance if x["kind"] == "revenue")
    cost = sum(x["debit"] - x["credit"] for x in performance if x["kind"] == "expense")
    action = (
        link("/trade/new?side=sale&kind=invoice", "+ Buat tagihan", "button primary")
        if actor["role"] != "viewer" and can_write("/trade/new?side=sale&kind=invoice")
        else badge("Mode peninjau · baca saja")
    )
    result = page_heading(
        "RUANG KERJA / IKHTISAR", "Gambaran usaha Anda", f"Periode bulan berjalan · {start} — {today}", action
    )
    cards = [
        ("Saldo bank", cash, "Seluruh histori hingga hari ini", "ink"),
        ("Piutang usaha", receivable, "Saldo akun piutang", ""),
        ("Pendapatan", revenue, "Periode bulan berjalan", ""),
        ("Beban", cost, "Periode bulan berjalan", ""),
    ]
    result += (
        '<section class="metrics" aria-label="Ringkasan keuangan">'
        + "".join(
            f'<article class="metric {tone}"><span>{label}</span><strong>{ac.amount_display(value)}</strong><small>{note}</small></article>'
            for label, value, note, tone in cards
        )
        + "</section>"
    )
    result += (
        '<div class="overview-grid"><section class="panel"><div class="panel-heading"><div><span class="eyebrow">BUKU YANG TERHUBUNG</span><h2>Transaksi terbaru</h2></div>'
        + link("/documents", "Lihat semua →")
        + "</div>"
        + table(
            ["Dokumen", "Tanggal", "Kontak / keterangan", "Status", "Total"], document_rows(conn, limit=6)
        )
        + '</section><aside class="panel insight"><span class="insight-icon">=</span><span class="eyebrow">KONTROL PEMBUKUAN</span><h2>Seimbang dan<br>dapat ditelusuri.</h2><p>Setiap transaksi diposting atomik ke jurnal. Telusuri nominal sampai dokumen asalnya.</p>'
        + badge("Debit = kredit", "mint")
        + "<hr><dl><dt>Metode inventori</dt><dd>Averaging</dd><dt>FIFO</dt><dd>OFF · terkunci</dd><dt>Sumber</dt><dd>Sintetis saja</dd></dl>"
        + link("/reports", "Buka neraca saldo →")
        + "</aside></div>"
    )
    result += (
        '<section class="next-strip"><div><span class="eyebrow">FONDASI, LALU BERTUMBUH</span><h2>Histori dipertahankan sejak awal.</h2><p>ID sumber, relasi dokumen, periode, dan audit sudah menjadi kontrak data.</p></div>'
        + link("/scope", "Lihat tahap implementasi →", "button secondary")
        + "</section>"
    )
    return result


def documents(
    conn: sqlite3.Connection, actor: sqlite3.Row, kind: str | None, params: dict[str, str] | None = None
) -> str:
    params = {**(params or {}), **({"kind": kind} if kind else {})}
    page = history.page_records(conn, "documents", params)
    names = {"invoice": "Histori tagihan", "expense": "Biaya", "manual": "Jurnal umum"}
    title = names.get(kind or "", "Seluruh dokumen")
    action = (
        link("/documents/new?" + urlencode({"kind": kind}), "+ Tambah " + title.lower(), "button primary")
        if kind in names and actor["role"] != "viewer" and can_write("/documents", {"kind": kind})
        else ""
    )
    if kind == "expense" and can_read("/expense-imports"):
        action += link("/expense-imports", "Impor sintetis", "button secondary")
    if kind == "invoice":
        action = (
            link("/trade/new?side=sale&kind=invoice", "+ Buat tagihan lengkap", "button primary")
            if actor["role"] != "viewer" and can_write("/trade/new?side=sale&kind=invoice")
            else ""
        )
    subtitle = (
        "Daftar ini menampilkan dokumen berjenis tagihan yang tercatat di Dokumen. Tagihan di Penjualan tampil pada daftar Penjualan tersendiri; periksa rincian pada setiap dokumen."
        if kind == "invoice"
        else "Dokumen terposting dan pembalik disimpan bersama histori jurnalnya."
    )
    tabs = (
        '<div class="tabs">'
        + "".join(
            link("/documents?" + urlencode({"kind": key}), label, "active" if key == kind else "")
            for key, label in names.items()
        )
        + link("/documents", "Semua", "active" if kind is None else "")
        + "</div>"
    )
    from .expenses_ui import status_cards

    return (
        page_heading("TRANSAKSI", title, subtitle, action)
        + tabs
        + (status_cards(conn, params) if kind == "expense" else "")
        + history.filters(
            "/documents",
            params,
            ('<input type="hidden" name="kind" value="' + h(kind) + '">' if kind else "")
            + (
                select(
                    "Status pembayaran saat ini",
                    "expense_status",
                    [
                        ("", "Semua"),
                        ("paid", "Lunas"),
                        ("partial", "Sebagian"),
                        ("unpaid", "Belum dibayar"),
                        ("void", "Dibatalkan"),
                    ],
                    params.get("expense_status", ""),
                ).replace(" required>", ">", 1)
                if kind == "expense"
                else ""
            ),
        )
        + '<section class="panel">'
        + table(
            ["Nomor", "Tanggal", "Kontak / keterangan", "Status", "Total"],
            document_rows(conn, kind, records=page.items),
        )
        + history.pager("/documents", params, page)
        + link(
            "/documents/export.csv?" + urlencode(params), "Ekspor seluruh hasil filter", "button secondary"
        )
        + (
            link("/expenses/print?" + urlencode(params), "Cetak seluruh hasil filter", "button secondary")
            if kind == "expense"
            else ""
        )
        + "</section>"
    )


def account_options(
    conn: sqlite3.Connection, kind: str | None = None, *, include_archived: bool = False
) -> list[tuple[str, str]]:
    return [
        (row["id"], f"{row['code']} · {row['name']}")
        for row in conn.execute(
            "SELECT * FROM accounts WHERE (?=1 OR active=1) AND (? IS NULL OR kind=?) ORDER BY code",
            (int(include_archived), kind, kind),
        )
    ]


def transaction_form(
    conn: sqlite3.Connection,
    csrf: str,
    kind: str,
    values: dict[str, Any] | None = None,
    *,
    actor: sqlite3.Row | None = None,
    expense_error: bool = False,
) -> str:
    data = values or {}
    today = date.today().isoformat()
    titles = {"invoice": "Buat tagihan penjualan", "expense": "Catat biaya", "manual": "Buat jurnal umum"}
    result = page_heading(
        "TRANSAKSI BARU",
        titles[kind],
        "Simpan akan memposting jurnal. Gunakan pembalik untuk mengoreksi transaksi terposting.",
    )
    encoding = ' enctype="multipart/form-data"' if kind == "expense" else ""
    editor_class = "panel editor expense-editor" if kind == "expense" else "panel editor"
    semantics = (
        ' aria-label="Catat biaya" aria-describedby="expense-form-error"'
        if kind == "expense" and expense_error
        else ""
    )
    result += f'<form class="{editor_class}" method="post" action="/documents"{encoding}{semantics}>{hidden(csrf, data.get("key"))}<input type="hidden" name="kind" value="{kind}"><div class="form-grid">'
    result += input_field("Tanggal transaksi", "date", data.get("date", today), "date")
    if kind == "invoice":
        result += input_field("Jatuh tempo", "due_date", data.get("due_date", today), "date")
    if kind != "manual":
        contacts = [
            (row["id"], row["name"])
            for row in conn.execute(
                "SELECT * FROM contacts WHERE (?='expense' OR kind='customer') ORDER BY name", (kind,)
            )
        ]
        result += select(
            "Pelanggan" if kind == "invoice" else "Penerima",
            "contact_id",
            contacts,
            data.get("contact_id", ""),
        )
    result += (
        input_field("Keterangan", "description", data.get("description", ""), extra='maxlength="500"')
        + "</div>"
    )
    if kind == "expense":
        from .expenses_ui import editor

        result += editor(conn, data, actor)
    else:
        rows = data.get("lines") or ([{}] if kind == "invoice" else [{}, {}])
        result += '<div class="line-editor" data-line-editor><div data-rows>'
        for row in rows:
            result += '<div class="line-row">'
            if kind == "invoice":
                options = [(p["id"], p["name"]) for p in conn.execute("SELECT * FROM products ORDER BY name")]
                from .product_lookup import selection as product_selection

                result += product_selection(
                    conn,
                    "Produk jasa / nonstok",
                    "line_product_id",
                    options,
                    str(row.get("product_id", "")),
                    text_scope="invoice",
                )
                result += input_field(
                    "Kuantitas",
                    "line_quantity",
                    row.get("quantity", "1"),
                    "number",
                    'min="0.001" step="0.001"',
                )
                result += input_field(
                    "Harga satuan (IDR)",
                    "line_price",
                    row.get("price", ""),
                    "number",
                    'min="0.01" step="0.01"',
                )
            else:
                result += select("Akun", "line_account_id", account_options(conn), row.get("account_id", ""))
                result += input_field(
                    "Debit (IDR)", "line_debit", row.get("debit", "0"), "number", 'min="0" step="0.01"'
                )
                result += input_field(
                    "Kredit (IDR)", "line_credit", row.get("credit", "0"), "number", 'min="0" step="0.01"'
                )
            result += '<button type="button" class="remove-line" aria-label="Hapus baris">×</button></div>'
        result += (
            '</div><button type="button" class="button secondary" data-add-line>+ Tambah baris</button></div>'
        )
        if kind == "invoice":
            products = {
                p["id"]: str(decimal_value(p["price_minor"])) for p in conn.execute("SELECT * FROM products")
            }
            result += (
                '<div id="product-prices" hidden '
                + " ".join(f'data-p-{h(k)}="{h(v)}"' for k, v in products.items())
                + '></div><p class="muted">Pembulatan per baris: half-up ke 0,01 IDR. Valuasi persediaan belum aktif.</p>'
            )
        else:
            result += '<p class="muted">Debit dan kredit wajib sama. Setiap baris hanya boleh mengisi salah satu sisi.</p>'
    result += (
        '<div class="form-actions">'
        + link("/documents?" + urlencode({"kind": kind}), "Batal", "button secondary")
        + '<button type="submit" class="button primary">Simpan & posting jurnal</button></div></form>'
    )
    return result


def decimal_value(minor: int) -> str:
    return f"{minor // 100}.{minor % 100:02}"


def document_detail(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    csrf: str,
    doc_id: str,
    data: dict[str, Any] | None = None,
    params: dict[str, str] | None = None,
) -> str:
    data = data or {}
    doc = conn.execute(
        "SELECT d.*,c.name contact FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id WHERE d.id=?",
        (doc_id,),
    ).fetchone()
    if not doc:
        raise ac.ValidationError("Dokumen tidak ditemukan.")
    from .document_snapshots import identity_for

    identity = identity_for(conn, "financial", doc_id)
    result = page_heading(
        "DOKUMEN / " + doc["kind"].upper(),
        doc["number"],
        doc["description"],
        link("/documents", "← Kembali ke dokumen", "button secondary"),
    )
    # Resolve source from the company's actual unique ledger relationship,
    # never from a caller-provided return URL or document ID.
    source = conn.execute(
        "SELECT id,number,side,kind FROM trade_documents WHERE ledger_document_id=? AND kind='invoice'",
        (doc_id,),
    ).fetchone()
    if source and can_read("/trade/" + source["id"]):
        from .trade_navigation import detail_query, list_context

        context = list_context(conn, params or {}, source["side"], source["kind"], prefixed=True)
        result += link(
            "/trade/" + source["id"] + detail_query(context),
            "← Kembali ke tagihan sumber",
            "button secondary",
        )
    if doc["kind"] == "expense":
        result += link("/documents/" + doc_id + "/print", "Cetak bukti Biaya", "button secondary")
    from .budgets import warning_notice

    result += warning_notice(conn, doc_id)
    result += (
        '<section class="panel document-summary"><div><span class="eyebrow">'
        + h((identity["contact"] or {}).get("name", "Jurnal internal"))
        + "</span><h2>"
        + ac.amount_display(doc["total_minor"])
        + "</h2>"
        + badge(
            "Dibatalkan dengan pembalik" if doc["status"] == "void" else "Terposting",
            "amber" if doc["status"] == "void" else "mint",
        )
        + "</div><dl><dt>Perusahaan saat dokumen dibuat</dt><dd>"
        + h(identity["company"]["name"])
        + "</dd><dt>Tanggal transaksi</dt><dd>"
        + h(doc["effective_date"])
        + "</dd><dt>Dibuat (UTC)</dt><dd>"
        + h(doc["created_at"])
        + "</dd><dt>Jatuh tempo</dt><dd>"
        + h(doc["due_date"] or "—")
        + '</dd><dt>ID sumber lokal</dt><dd class="mono">'
        + h(doc["id"])
        + "</dd></dl></section>"
    )
    if identity["notice"]:
        result += '<p class="alert" role="note">' + h(identity["notice"]) + "</p>"
    if identity["company"].get("logo_sha256"):
        result += (
            '<img width="120" alt="Logo perusahaan pada dokumen" src="/documents/'
            + h(doc_id)
            + '/snapshot-logo">'
        )
    from .expenses_ui import detail as expense_detail

    result += expense_detail(conn, doc_id)
    items = conn.execute(
        "SELECT * FROM document_lines WHERE document_id=? ORDER BY sequence", (doc_id,)
    ).fetchall()
    if items:
        result += (
            '<section class="panel"><div class="panel-heading"><h2>Rincian tagihan</h2></div>'
            + table(
                ["Deskripsi", "Kuantitas", "Harga satuan", "Jumlah"],
                [
                    [
                        h(x["description"]),
                        (f"{x['quantity_milli'] // 1000}.{x['quantity_milli'] % 1000:03}")
                        .rstrip("0")
                        .rstrip("."),
                        ac.amount_display(x["unit_price_minor"]),
                        ac.amount_display(x["amount_minor"]),
                    ]
                    for x in items
                ],
            )
            + "</section>"
        )
    journal = conn.execute(
        """SELECT l.*,a.code,a.name FROM journal_lines l JOIN accounts a ON a.id=l.account_id
          JOIN journal_entries e ON e.id=l.entry_id WHERE e.document_id=? ORDER BY l.rowid""",
        (doc_id,),
    ).fetchall()
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Jurnal terposting</h2>'
        + badge("Debit = kredit", "mint")
        + "</div>"
        + table(
            ["Akun", "Keterangan", "Debit", "Kredit"],
            [
                [
                    link(
                        "/reports?"
                        + urlencode(
                            {
                                "report": "ledger",
                                "account": x["account_id"],
                                "start": doc["effective_date"],
                                "end": doc["effective_date"],
                            }
                        ),
                        x["code"] + " · " + x["name"],
                    ),
                    h(x["description"]),
                    ac.amount_display(x["debit_minor"]),
                    ac.amount_display(x["credit_minor"]),
                ]
                for x in journal
            ],
        )
        + "</section>"
    )
    links = conn.execute(
        """SELECT d.*,l.relation FROM document_links l JOIN documents d ON d.id=CASE WHEN l.source_document_id=?
           THEN l.target_document_id ELSE l.source_document_id END WHERE l.source_document_id=? OR l.target_document_id=?""",
        (doc_id, doc_id, doc_id),
    ).fetchall()
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Dokumen terkait</h2></div>'
        + table(
            ["Dokumen", "Relasi", "Tanggal", "Nominal"],
            [
                [
                    link("/documents/" + x["id"], x["number"]),
                    h(x["relation"]),
                    h(x["effective_date"]),
                    ac.amount_display(x["total_minor"]),
                ]
                for x in links
            ],
        )
        + "</section>"
    )
    paid = ac.paid_amount(conn, doc_id) if doc["kind"] == "invoice" else 0
    if doc["kind"] == "invoice":
        remaining = doc["total_minor"] - paid
        result += (
            '<section class="panel editor"><h2>Pembayaran</h2><p>Sudah diterima <b>'
            + ac.amount_display(paid)
            + "</b> · Sisa <b>"
            + ac.amount_display(remaining if doc["status"] != "void" else 0)
            + "</b></p>"
        )
        if (
            actor["role"] != "viewer"
            and doc["status"] == "posted"
            and remaining > 0
            and can_write("/documents/" + doc_id + "/payment")
        ):
            result += (
                f'<form method="post" action="/documents/{h(doc_id)}/payment">{hidden(csrf, data.get("key"))}<div class="form-grid">'
                + input_field(
                    "Tanggal penerimaan",
                    "date",
                    data.get("date", max(date.today().isoformat(), doc["effective_date"])),
                    "date",
                )
                + input_field(
                    "Nominal diterima (IDR)",
                    "amount",
                    data.get("amount", decimal_value(remaining)),
                    "number",
                    'min="0.01" step="0.01"',
                )
                + '</div><p class="muted">Tujuan: Bank Operasional. Pembayaran diposting tepat sekali.</p><button class="button primary" type="submit">Terima pembayaran</button></form>'
            )
        result += "</section>"
    cash_managed = conn.execute(
        "SELECT id,'multiline' family FROM bank_cash_documents WHERE document_id=? UNION ALL SELECT id,'single' family FROM bank_operations WHERE document_id=? LIMIT 1",
        (doc_id, doc_id),
    ).fetchone()
    if cash_managed:
        target = (
            "/bank/cash-documents/" if cash_managed["family"] == "multiline" else "/bank/operations/"
        ) + cash_managed["id"]
        result += '<section class="panel editor"><p class="alert" role="note">Pembalikan transaksi ini dilakukan melalui modul Kas &amp; Bank agar rekonsiliasi dan histori tetap terjaga.</p>'
        if can_read(target):
            result += link(target, "Buka transaksi Kas & Bank", "button secondary")
        result += "</section>"
    if (
        actor["role"] != "viewer"
        and doc["status"] == "posted"
        and doc["kind"] in {"invoice", "expense", "manual"}
        and not cash_managed
        and not paid
        and can_write("/documents/" + doc_id + "/reverse")
        and not conn.execute(
            "SELECT 1 FROM expense_profiles WHERE document_id=? AND claim_id IS NOT NULL", (doc_id,)
        ).fetchone()
    ):
        result += (
            '<details class="panel editor"><summary>Batalkan melalui jurnal pembalik</summary><p>Dokumen dan jurnal asal tetap tersimpan. Pilih tanggal periode terbuka dan alasan.</p>'
            + f'<form method="post" action="/documents/{h(doc_id)}/reverse">{hidden(csrf, data.get("key"))}<div class="form-grid">'
            + input_field(
                "Tanggal pembalik", "date", max(date.today().isoformat(), doc["effective_date"]), "date"
            )
            + input_field("Alasan", "reason", data.get("reason", ""), extra='maxlength="500"')
            + '</div><button type="submit" class="button danger">Posting pembalik</button></form></details>'
        )
    events = conn.execute(
        "SELECT e.*,u.name actor FROM audit_events e LEFT JOIN users u ON u.id=e.actor_id WHERE entity_id=? ORDER BY sequence",
        (doc_id,),
    ).fetchall()
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Riwayat dokumen</h2></div>'
        + table(
            ["UTC", "Pelaku", "Tindakan"],
            [[h(x["created_at"]), h(x["actor"] or "Sistem"), h(x["action"])] for x in events],
        )
        + "</section>"
    )
    return result


def contact_filters(conn: sqlite3.Connection, params: dict[str, Any]) -> str:
    groups = conn.execute("SELECT id,name,active FROM contact_groups ORDER BY name,id").fetchall()
    return (
        select(
            "Tampilkan kontak",
            "archive",
            [("all", "Dengan arsip"), ("active", "Aktif saja"), ("archived", "Arsip saja")],
            params.get("archive", "all"),
        )
        + '<label>Grup kontak<select name="group_id" aria-label="Grup kontak"><option value="">Semua grup</option>'
        + "".join(
            '<option value="'
            + h(row["id"])
            + '" '
            + ("selected" if row["id"] == params.get("group_id") else "")
            + ">"
            + h(row["name"])
            + (" · arsip" if not row["active"] else "")
            + "</option>"
            for row in groups
        )
        + "</select></label>"
    )


def account_column_controls(params: dict[str, Any], *, editable: bool = False) -> str:
    selected = history.account_columns(params)
    if not editable:
        return "".join(
            '<input type="hidden" name="' + h(key) + '" value="' + h(value) + '">'
            for key, value in history.account_params(params).items()
            if key in history.ACCOUNT_COLUMN_KEYS
        )
    return (
        '<fieldset class="account-columns" aria-describedby="account-columns-help"><legend>Kolom metadata daftar</legend>'
        '<p id="account-columns-help">Pilih minimal satu kolom. Pilihan ini hanya mengubah tabel daftar dasar; CSV tetap seluruh 13 field metadata dan cetak memakai pilihan kolomnya sendiri. Saldo mengikuti izin laporan.</p>'
        '<input type="hidden" name="list_columns" value="selected">'
        + "".join(
            '<label><input type="checkbox" name="col_'
            + key
            + '" value="1"'
            + (" checked" if key in selected else "")
            + ">"
            + h(label)
            + "</label>"
            for key, label in history.ACCOUNT_LIST_COLUMNS.items()
        )
        + "</fieldset>"
    )


def account_filters(params: dict[str, Any]) -> str:
    return (
        select(
            "Kategori akun",
            "category",
            [("", "Semua kategori"), *ac.KINDS.items()],
            params.get("category", ""),
        ).replace(" required>", ">")
        + select(
            "Status akun",
            "archive",
            [("all", "Semua"), ("active", "Aktif"), ("archived", "Arsip")],
            params.get("archive", "all"),
        )
        + select(
            "Urutkan akun",
            "sort",
            [(key, value[0]) for key, value in history.ACCOUNT_SORTS.items()],
            params.get("sort", "name"),
        )
        + select(
            "Arah urutan", "direction", [("asc", "Naik"), ("desc", "Turun")], params.get("direction", "asc")
        )
        + account_column_controls(params)
    )


def account_detail_url(identity: str, params: dict[str, Any], origin: str) -> str:
    return (
        "/master/accounts/"
        + identity
        + "?"
        + urlencode({**history.account_navigation_params(params, origin), "origin": origin})
    )


def master_list(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    kind: str,
    query: str = "",
    params: dict[str, str] | None = None,
) -> str:
    params = {**(params or {}), "q": query}
    page = history.page_records(conn, kind, params)
    title = {"accounts": "Bagan akun", "contacts": "Kontak", "products": "Produk"}[kind]
    action = (
        link("/master/new?" + urlencode({"kind": kind}), "+ Tambah " + title.lower(), "button primary")
        if actor["role"] != "viewer"
        and can_write("/master/" + kind, {"track_stock": False} if kind == "products" else None)
        else ""
    )
    if kind in {"accounts", "contacts"}:
        action += link(
            "/master/"
            + kind
            + ("?" + urlencode(history.account_params(params)) if kind == "accounts" else ""),
            "Daftar & histori" if kind == "accounts" else "Profil & grup kontak",
            "button secondary",
        )
        if kind == "accounts":
            action += link(
                "/accounts/tree?" + urlencode(history.account_params(params)),
                "Pohon akun",
                "button secondary",
            )
            action += link(
                "/accounts/print?" + urlencode(history.account_params(params)),
                "Cetak metadata akun",
                "button secondary",
            )
    elif kind == "products":
        action += link("/variants", "Varian produk", "button secondary")
    result = page_heading(
        "DATA UTAMA",
        title,
        "Data utama perusahaan aktif. Perubahan berversi dan arsip menjaga histori transaksi.",
        action,
    )
    result += (
        "<p>Tanggal filter mengikuti tanggal pembuatan master (UTC), termasuk data arsip.</p>"
        + history.filters(
            "/" + kind,
            params,
            account_filters(params)
            if kind == "accounts"
            else contact_filters(conn, params)
            if kind == "contacts"
            else "",
        )
    )
    if kind == "accounts":
        result += (
            '<form class="report-filters" method="get" action="/accounts" aria-label="Kolom daftar akun">'
            + "".join(
                '<input type="hidden" name="' + h(key) + '" value="' + h(value) + '">'
                for key, value in history.account_params(params).items()
                if key not in history.ACCOUNT_COLUMN_KEYS
            )
            + account_column_controls(params, editable=True)
            + '<button class="button primary" type="submit">Terapkan kolom daftar</button></form>'
        )
    rows = page.items
    output = []
    if kind == "accounts":
        selected_columns = history.account_columns(params)
        balance_date = date.today().isoformat()
        show_balances = can_read("/reports?report=trial")
        balances = (
            {
                row["account_id"]: row["balance"]
                for row in conn.execute(
                    "SELECT l.account_id,SUM(l.debit_minor-l.credit_minor) balance FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id WHERE e.state='posted' AND e.effective_date<=? GROUP BY l.account_id",
                    (balance_date,),
                )
            }
            if show_balances
            else {}
        )
        for row in rows:
            ledger = "/reports?" + urlencode({"report": "ledger", "account": row["id"]})
            detail = account_detail_url(row["id"], params, "/accounts")
            metadata_cells = {
                key: h(row[key] if row[key] is not None else "") for key in history.ACCOUNT_LIST_COLUMNS
            }
            metadata_cells.update(
                {
                    "code": link(detail, row["code"]),
                    "id": link(detail, row["id"]),
                    "name": link(ledger, row["name"]) if can_read(ledger) else h(row["name"]),
                    "kind": h(ac.KINDS[row["kind"]]),
                    "account_status": badge(
                        "Aktif" if row["account_active"] else "Arsip",
                        "mint" if row["account_active"] else "amber",
                    ),
                }
            )
            output.append(
                [metadata_cells[key] for key in selected_columns]
                + (
                    [link(detail, "Rincian akun")]
                    if not {"code", "id"}.intersection(selected_columns)
                    else []
                )
                + ([ac.amount_display(balances.get(row["id"], 0))] if show_balances else [])
            )
        headings = (
            [history.ACCOUNT_LIST_COLUMNS[key] for key in selected_columns]
            + (["Rincian"] if not {"code", "id"}.intersection(selected_columns) else [])
            + (["Saldo per " + balance_date + " (debit + / kredit −)"] if show_balances else [])
        )
    elif kind == "contacts":
        for row in rows:
            output.append(
                [
                    h(row["code"]),
                    link("/master/contacts/" + row["id"], row["name"]),
                    h({"customer": "Pelanggan", "vendor": "Vendor", "other": "Lainnya"}[row["kind"]]),
                    h(row["email"] or "—"),
                    h(row["address"] or "—"),
                ]
            )
        headings = ["Kode", "Nama", "Jenis", "Email", "Alamat"]
    else:
        for row in rows:
            from . import inventory

            output.append(
                [
                    h(row["sku"]),
                    link("/master/products/" + row["id"] + "/edit", row["name"])
                    if actor["role"] != "viewer" and can_write("/master/products/" + row["id"] + "/edit")
                    else h(row["name"]),
                    h(row["unit"]),
                    ac.amount_display(row["price_minor"]),
                    badge(
                        "Stok · Averaging"
                        if inventory.is_stock(conn, row["id"])
                        else "Paket komposisi"
                        if inventory.is_bundle(conn, row["id"])
                        else "Jasa / nonstok",
                        "mint",
                    ),
                ]
            )
        headings = ["SKU", "Produk", "Satuan", "Harga jual", "Pelacakan"]
        result += '<div class="alert info">Aktifkan profil stok dan komposisi paket di Inventori. Gunakan Dokumen penjualan/pembelian untuk produk stok agar HPP ikut diposting.</div>'
    if actor["role"] != "viewer" and any(
        can_write("/master/" + kind + "/" + row["id"] + "/edit") for row in rows
    ):
        headings.append("Pengelolaan")
        for row, cells in zip(rows, output, strict=True):
            target = "/master/" + kind + "/" + row["id"] + "/edit"
            cells.append(link(target, "Ubah / arsip") if can_write(target) else "—")
    master_table = table(headings, output)
    if kind == "accounts":
        master_table = master_table.replace(
            '<div class="table-wrap">',
            '<div class="table-wrap" role="region" aria-label="Daftar metadata akun" tabindex="0">',
            1,
        )
    return (
        result
        + '<section class="panel">'
        + master_table
        + history.pager("/" + kind, params, page)
        + link(
            "/" + kind + "/export.csv?" + urlencode(params), "Ekspor seluruh hasil filter", "button secondary"
        )
        + "</section>"
    )


def _product_tracking_fields(conn: sqlite3.Connection, data: dict[str, Any]) -> str:
    from .product_policy import tracking_decision

    invalid = False
    try:
        decision = tracking_decision(conn, data)
    except ac.ValidationError:
        # An invalid posted selection must stay unselected on the error form;
        # it must not reapply a company default or trigger another render error.
        decision = tracking_decision(conn, {})
        invalid = True
    inventory_write = can_write("/inventory/new")
    selected = "" if invalid else "1" if decision["effective"] else "0"
    if selected == "1" and not inventory_write:
        selected = ""
    result = (
        '<input type="hidden" name="track_stock_present" value="1">'
        '<label>Pelacakan produk baru<select name="track_stock" aria-label="Pelacakan produk baru" required>'
        '<option value="" ' + ("selected" if selected == "" else "") + ">Pilih status produk…</option>"
        '<option value="0" ' + ("selected" if selected == "0" else "") + ">Nonstok / jasa</option>"
        '<option value="1" '
        + ("selected" if selected == "1" else "")
        + (" disabled" if not inventory_write else "")
        + '>Stok · Averaging</option></select></label><p class="muted">Pengaturan perusahaan: '
        + ("Stok · Averaging" if decision["default"] else "Nonstok / jasa")
        + ". Pilihan ini berlaku untuk produk baru. Saldo awal stok nol; mutasi dan saldo awal dicatat lewat Inventori.</p>"
    )
    if not inventory_write:
        result += '<p class="muted">Pembuatan produk stok memerlukan izin menulis Inventori. Pilih Nonstok / jasa secara eksplisit bila sesuai dengan produk ini; pengaturan perusahaan tidak diubah.</p>'
    if invalid:
        result += '<p class="muted">Pilihan pelacakan tidak valid. Pilih ulang status produk.</p>'
    return result


def master_form(conn: sqlite3.Connection, csrf: str, kind: str, values: dict[str, Any] | None = None) -> str:
    data = values or {}
    title = {"accounts": "akun", "contacts": "kontak", "products": "produk"}[kind]
    result = page_heading(
        "DATA UTAMA / BARU",
        "Tambah " + title,
        "Kode harus unik. Tidak mengubah saldo atau jurnal yang sudah ada.",
    )
    result += f'<form class="panel editor" method="post" action="/master/{kind}">{hidden(csrf, data.get("key"))}<div class="form-grid">'
    result += input_field("Kode / SKU", "code", data.get("code", ""), extra='maxlength="40"') + input_field(
        "Nama", "name", data.get("name", ""), extra='maxlength="200"'
    )
    if kind == "accounts":
        result += select("Kategori", "kind", list(ac.KINDS.items()), data.get("kind", ""))
    elif kind == "contacts":
        result += select(
            "Jenis",
            "kind",
            [("customer", "Pelanggan"), ("vendor", "Vendor"), ("other", "Lainnya")],
            data.get("kind", ""),
        )
        result += input_field(
            "Email (opsional)", "email", data.get("email", ""), "email", 'maxlength="254"', False
        )
        result += input_field(
            "Alamat (opsional)", "address", data.get("address", ""), extra='maxlength="500"', required=False
        )
    else:
        result += _product_tracking_fields(conn, data)
        for field, label in (("sale_enabled", "Boleh dijual"), ("purchase_enabled", "Boleh dibeli")):
            result += select(
                label, "meta_" + field, [("1", "Ya"), ("0", "Tidak")], str(data.get("meta_" + field, "1"))
            )
        result += input_field("Satuan", "unit", data.get("unit", "sesi"), extra='maxlength="30"')
        result += input_field(
            "Harga jual (IDR)", "price", data.get("price", "0"), "number", 'min="0" step="0.01"'
        )
        result += input_field(
            "Harga beli default IDR (opsional; bukan HPP)",
            "purchase_price",
            data.get("purchase_price", ""),
            "number",
            'min="0" step="0.01"',
            required=False,
        )
        for field, label in (
            ("category", "Kategori produk (opsional)"),
            ("description", "Deskripsi (opsional)"),
            ("barcode", "Barcode (opsional)"),
        ):
            result += input_field(
                label,
                "meta_" + field,
                data.get("meta_" + field, ""),
                extra='maxlength="2000"',
                required=False,
            )
        result += select(
            "Akun pendapatan",
            "revenue_account_id",
            account_options(conn, "revenue"),
            data.get("revenue_account_id", ""),
        )
    result += (
        '</div><div class="form-actions">'
        + link("/" + kind, "Batal", "button secondary")
        + '<button class="button primary" type="submit">Simpan '
        + title
        + "</button></div></form>"
    )
    return result


def reports(conn: sqlite3.Connection, params: dict[str, str]) -> str:
    today = date.today().isoformat()
    start = params.get("start") or today[:7] + "-01"
    end = params.get("end") or today
    ac.iso_date(start)
    ac.iso_date(end)
    report = params.get("report", "trial")
    labels = {
        "trial": "Neraca saldo",
        "ledger": "Buku besar",
        "balance": "Neraca",
        "profit": "Laba rugi",
        "journal": "Jurnal transaksi",
    }
    if report not in labels:
        raise ac.ValidationError("Laporan tidak tersedia.")
    result = page_heading(
        "LAPORAN / BUKU YANG SAMA",
        labels[report],
        "Dihitung langsung dari jurnal terposting, termasuk jurnal pembalik.",
    )
    result += (
        '<div class="tabs">'
        + "".join(
            link(
                "/reports?" + urlencode({"report": key, "start": start, "end": end}),
                label,
                "active" if key == report else "",
            )
            for key, label in labels.items()
        )
        + "</div>"
    )
    result += (
        f'<form class="report-filters" method="get"><input type="hidden" name="report" value="{report}">'
        + input_field("Dari", "start", start, "date")
        + input_field("Sampai", "end", end, "date")
    )
    account_id = params.get("account") or ac.system_account(conn, "bank")
    if report == "ledger":
        result += select("Akun", "account", account_options(conn, include_archived=True), account_id)
    result += '<button class="button primary" type="submit">Terapkan periode</button></form>'
    tb = ac.trial_balance(conn, start, end)
    if report == "trial":
        opening = sum(x["opening"] for x in tb)
        debit, credit = sum(x["debit"] for x in tb), sum(x["credit"] for x in tb)
        result += (
            '<section class="panel"><div class="panel-heading"><h2>Awal + mutasi = akhir</h2>'
            + badge("Seimbang" if debit == credit and opening == 0 else "Periksa selisih", "mint")
            + "</div>"
        )
        rows = [
            [
                h(x["code"]),
                link(
                    "/reports?"
                    + urlencode({"report": "ledger", "account": x["id"], "start": start, "end": end}),
                    x["name"],
                ),
                ac.amount_display(x["opening"]),
                ac.amount_display(x["debit"]),
                ac.amount_display(x["credit"]),
                ac.amount_display(max(x["closing"], 0)),
                ac.amount_display(max(-x["closing"], 0)),
            ]
            for x in tb
        ]
        rows.append(
            [
                "<b>Total</b>",
                "",
                ac.amount_display(opening),
                f"<b>{ac.amount_display(debit)}</b>",
                f"<b>{ac.amount_display(credit)}</b>",
                f"<b>{ac.amount_display(sum(max(x['closing'], 0) for x in tb))}</b>",
                f"<b>{ac.amount_display(sum(max(-x['closing'], 0) for x in tb))}</b>",
            ]
        )
        result += (
            table(
                [
                    "Kode",
                    "Akun",
                    "Saldo awal (D+ / K−)",
                    "Mutasi debit",
                    "Mutasi kredit",
                    "Akhir debit",
                    "Akhir kredit",
                ],
                rows,
            )
            + "</section>"
        )
    elif report == "ledger":
        opening, movements = ac.ledger(conn, account_id, start, end)
        rows = [
            [
                h(x["effective_date"]),
                link("/documents/" + x["document_id"], x["number"]),
                h(x["description"]),
                ac.amount_display(x["debit_minor"]),
                ac.amount_display(x["credit_minor"]),
                ac.amount_display(x["balance"]),
            ]
            for x in movements
        ]
        result += (
            '<section class="panel"><div class="panel-heading"><h2>Saldo awal '
            + ac.amount_display(opening)
            + "</h2><span>Debit + / kredit −</span></div>"
            + table(["Tanggal", "Dokumen sumber", "Keterangan", "Debit", "Kredit", "Saldo berjalan"], rows)
            + "</section>"
        )
    elif report == "profit":
        from .periods import performance_trial_balance

        tb = performance_trial_balance(conn, start, end)
        revenue = sum(x["credit"] - x["debit"] for x in tb if x["kind"] == "revenue")
        costs = sum(x["debit"] - x["credit"] for x in tb if x["kind"] == "expense")
        rows = [
            [
                h(ac.KINDS[x["kind"]]),
                link(
                    "/reports?"
                    + urlencode({"report": "ledger", "account": x["id"], "start": start, "end": end}),
                    x["name"],
                ),
                ac.amount_display(
                    (x["credit"] - x["debit"]) if x["kind"] == "revenue" else x["debit"] - x["credit"]
                ),
            ]
            for x in tb
            if x["kind"] in {"revenue", "expense"}
        ]
        rows += [["<b>Laba periode</b>", "", f"<b>{ac.amount_display(revenue - costs)}</b>"]]
        result += (
            '<section class="panel">' + table(["Kelompok", "Akun", "Nominal periode"], rows) + "</section>"
        )
    elif report == "balance":
        assets = sum(x["closing"] for x in tb if x["kind"] == "asset")
        liabilities = -sum(x["closing"] for x in tb if x["kind"] == "liability")
        equity = -sum(x["closing"] for x in tb if x["kind"] == "equity")
        profit = -sum(x["closing"] for x in tb if x["kind"] in {"revenue", "expense"})
        result += (
            '<div class="alert info">Neraca adalah saldo kumulatif sampai '
            + h(end)
            + ". Laba kumulatif ditampilkan terpisah dalam ekuitas. Tutup buku/pembukaan kembali tersedia melalui Periode; pembanding disimpan terpisah dan tidak diposting ulang.</div>"
        )
        rows = [
            [
                h(ac.KINDS[x["kind"]]),
                h(x["code"] + " · " + x["name"]),
                ac.amount_display(x["closing"] if x["kind"] == "asset" else -x["closing"]),
            ]
            for x in tb
            if x["kind"] in {"asset", "liability", "equity"}
        ]
        rows += [
            ["Ekuitas", "Laba kumulatif seluruh histori", ac.amount_display(profit)],
            ["<b>Total aset</b>", "", f"<b>{ac.amount_display(assets)}</b>"],
            ["<b>Liabilitas + ekuitas</b>", "", f"<b>{ac.amount_display(liabilities + equity + profit)}</b>"],
        ]
        result += (
            '<section class="panel"><div class="panel-heading"><h2>Posisi keuangan</h2>'
            + badge("Seimbang" if assets == liabilities + equity + profit else "Selisih", "mint")
            + "</div>"
            + table(["Kelompok", "Akun", "Saldo akhir"], rows)
            + "</section>"
        )
    else:
        entries = conn.execute(
            """SELECT e.*,d.number,a.code,a.name,l.debit_minor,l.credit_minor FROM journal_entries e
           JOIN journal_lines l ON l.entry_id=e.id JOIN accounts a ON a.id=l.account_id JOIN documents d ON d.id=e.document_id
           WHERE e.state='posted' AND e.effective_date BETWEEN ? AND ? ORDER BY e.effective_date,e.created_at,e.id,l.rowid""",
            (start, end),
        ).fetchall()
        result += (
            '<section class="panel">'
            + table(
                ["Tanggal", "Sumber", "Akun", "Debit", "Kredit"],
                [
                    [
                        h(x["effective_date"]),
                        link("/documents/" + x["document_id"], x["number"]),
                        h(x["code"] + " · " + x["name"]),
                        ac.amount_display(x["debit_minor"]),
                        ac.amount_display(x["credit_minor"]),
                    ]
                    for x in entries
                ],
            )
            + "</section>"
        )
    result += '<p class="small">Tanggal transaksi menentukan periode laporan; waktu pembuatan disimpan terpisah dalam UTC. Tidak ada data sumber yang diimpor.</p>'
    return result


def settings(
    conn: sqlite3.Connection, actor: sqlite3.Row, csrf: str, values: dict[str, Any] | None = None
) -> str:
    company = conn.execute("SELECT * FROM company WHERE id=1").fetchone()
    data = values or dict(company)
    result = page_heading(
        "PENGATURAN / FONDASI",
        "Atur ruang kerja",
        "Konfigurasi lokal berversi. Penguncian periode berlaku untuk semua posting dan pembalik.",
    )
    if actor["role"] == "owner":
        result += (
            '<form class="panel editor" method="post" action="/settings">'
            + hidden(csrf, data.get("key"))
            + '<h2>Entitas & periode</h2><div class="form-grid">'
            + input_field("Nama entitas sintetis", "name", data.get("name", ""), extra='maxlength="200"')
            + input_field(
                "Kunci transaksi sampai (opsional)",
                "lock_date",
                data.get("lock_date") or "",
                "date",
                required=False,
            )
            + '</div><p class="muted">Kunci manual hanya dapat dimajukan melalui pengaturan ini. Untuk tutup tahun yang memenuhi syarat, gunakan Buka kembali tahun di Periode &amp; pembukaan; kunci sebelumnya akan dipulihkan. Pengecualian per peran belum tersedia.</p><button class="button primary" type="submit">Simpan pengaturan</button></form>'
        )
    else:
        result += (
            '<section class="panel editor"><h2>Entitas & periode</h2><p>'
            + h(company["name"])
            + "</p><p>Terkunci sampai: "
            + h(company["lock_date"] or "Belum ada")
            + '</p><p class="muted">Hanya pemilik yang dapat mengubah pengaturan.</p></section>'
        )
    result += (
        '<section class="panel editor"><div class="panel-heading"><h2>Kebijakan inventori</h2>'
        + badge("Averaging", "mint")
        + '</div><div class="switch-row"><div><strong>Gunakan metode FIFO</strong><p>OFF · terkunci sesuai bukti UI sumber. Mesin Averaging lokal teruji dengan data sintetis; kesetaraan algoritme sumber belum terbukti.</p></div><button class="switch" type="button" role="switch" aria-checked="false" aria-label="FIFO nonaktif dan terkunci" disabled><span></span></button></div></section>'
    )
    users = conn.execute("SELECT name,email,role,active FROM users ORDER BY name").fetchall()
    if actor["role"] == "owner":
        result += (
            '<section class="panel"><div class="panel-heading"><h2>Pengguna lokal</h2><span>Dikelola lewat CLI</span></div>'
            + table(
                ["Nama", "Email", "Peran", "Status"],
                [
                    [h(x["name"]), h(x["email"]), h(x["role"]), badge("Aktif" if x["active"] else "Nonaktif")]
                    for x in users
                ],
            )
            + '<p class="panel-note">owner: pengaturan + posting · accountant: posting + master · viewer: baca saja. Tidak ada OAuth atau layanan identitas eksternal.</p></section>'
        )
    return result


def audit_view(conn: sqlite3.Connection, params: dict[str, str] | None = None) -> str:
    params = params or {}
    page = history.page_records(conn, "audit", params)
    events = page.items
    rows = []
    for x in events:
        target = (
            link("/documents/" + x["entity_id"], x["entity_id"][:8] + "…")
            if x["entity_type"] == "document"
            else h(x["entity_type"] + " / " + x["entity_id"][:8])
        )
        rows.append(
            [
                h(x["sequence"]),
                h(x["created_at"]),
                h(x["actor"] or "Sistem"),
                h(x["action"]),
                target,
                '<code class="audit-payload">' + h(x["payload_json"]) + "</code>",
            ]
        )
    return (
        page_heading(
            "HISTORI / APPEND-ONLY",
            "Jejak audit",
            "Seluruh histori dapat ditelusuri per halaman. Tanggal audit memakai UTC; perubahan/penghapusan audit diblokir database.",
        )
        + history.filters("/audit", params)
        + '<section class="panel">'
        + table(["#", "Waktu UTC", "Pelaku", "Aksi", "Entitas", "Rincian"], rows)
        + history.pager("/audit", params, page)
        + link("/audit/export.csv?" + urlencode(params), "Ekspor seluruh hasil filter", "button secondary")
        + "</section>"
    )


def scope_view() -> str:
    import json

    from .db import ROOT

    matrix = json.loads((ROOT / "docs/coverage-matrix.json").read_text())
    labels = {
        "implemented_local": "Tersedia lokal",
        "local_complete": "Kriteria lokal teruji",
        "partial": "Baseline tersedia / acceptance parsial",
        "excluded": "Di luar paket/cakupan",
        "eligibility_unknown": "Kelayakan belum terbukti",
        "operational_gate": "Aktivasi eksternal belum dilakukan",
        "synthetic_adapter_only": "Adapter simulasi",
        "blocked": "Belum tersedia",
        "remaining": "Belum selesai",
    }
    result = page_heading(
        "CAKUPAN / BUKTI / PENGUJIAN",
        "Apa yang sudah tersedia",
        "Paket Elite, tanpa POS. Status implementasi lokal dibedakan dari kesetaraan sumber dan kesiapan produksi.",
        link("/scope.csv", "Unduh matriks CSV", "button")
        + link("/help", "Panduan lokal", "button secondary"),
    )
    overlay = matrix.get("acceptance_overlay_0_26") or {}
    recorded_at = overlay.get("applied_at_utc") or matrix.get("generated_at_utc") or "tanggal tidak tersedia"
    recorded_release = overlay.get("actual_release") or "versi tidak tersedia"
    result += (
        '<p class="alert info">Snapshot metadata cakupan: '
        + h(recorded_at)
        + " · rilis "
        + h(recorded_release)
        + ". Ini bukan status terkini otomatis; lihat bukti penerimaan terbaru secara terpisah.</p>"
    )
    summary = [
        [h(labels.get(status, status)), h(count)] for status, count in sorted(matrix["status_counts"].items())
    ]
    result += '<section class="panel">' + table(["Status", "Halaman sumber"], summary) + "</section>"
    result += '<section class="panel editor"><h2>Acceptance berdasarkan perilaku</h2><p>Route/menu dan suite modul yang lulus tidak otomatis menyelesaikan halaman sumber. Kriteria field/perilaku, tes, hash source yang tercatat dan sisa pekerjaan ditampilkan terpisah. Baseline yang berfungsi tetap parsial sampai acceptance tersebut ditinjau.</p><p>Data seluruhnya sintetis. Tidak ada koneksi Kledo, migrasi bisnis nyata, pengiriman email/WhatsApp, aktivasi pembayaran, atau meterai sah. Adapter offline/fake tidak dihitung sebagai integrasi live selesai.</p><p>FIFO OFF dan terkunci; Averaging lokal bukan bukti algoritme sumber identik. Tanggal konversi, pembanding dan jurnal tertua yang pernah terlihat tidak membuktikan sejarah sumber lengkap.</p></section>'
    groups: dict[str, list[Any]] = {}
    for row in matrix["rows"]:
        groups.setdefault(row["group"], []).append(row)
    for group, leaves in groups.items():
        rows = []
        for leaf in leaves:
            status = leaf["implementation_status"]
            title = link(leaf["route"], leaf["page"]) if leaf["route"] else h(leaf["page"])
            rows.append(
                [
                    h(leaf["leaf_id"]),
                    title,
                    badge(labels.get(status, status), "mint" if status == "local_complete" else "neutral"),
                    h(leaf["implemented_behavior"])
                    + '<p class="small">Kriteria snapshot: '
                    + h(leaf.get("criteria_passed", 0))
                    + "/"
                    + h(leaf.get("criteria_total", 0))
                    + " · "
                    + h(leaf.get("acceptance_status", "not_reviewed"))
                    + "</p>",
                    h(leaf["blocker_or_residual"])
                    + "<p>"
                    + h(" · ".join(leaf.get("remaining_behaviors", [])))
                    + "</p>",
                ]
            )
        result += (
            '<details class="panel"><summary><strong>'
            + h(group)
            + " · "
            + str(len(leaves))
            + "</strong></summary>"
            + table(["ID", "Halaman", "Status", "Perilaku lokal", "Batas / residual"], rows)
            + "</details>"
        )
    return result
