"""Nonposting reconciliation of explicitly supplied synthetic historical evidence.

No file, workbook, network, database, staging import, or source data access.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from typing import Any

from . import accounting as ac
from . import asset_history_preflight

FORMAT = "lajur-synthetic-history-controls-v1"
META = {"source_company", "source_system"}


def _only_keys(record: dict[str, Any], allowed: set[str], label: str) -> None:
    if any(not isinstance(key, str) for key in record):
        raise ac.ValidationError(f"Kunci {label} wajib teks.")
    unsupported = sorted(set(record) - allowed)
    if unsupported:
        raise ac.ValidationError(f"Field {label} tidak didukung: {', '.join(unsupported)}; jangan abaikan.")


def _identity(value: Any, label: str) -> str:
    if not isinstance(value, str) or value != value.strip():
        raise ac.ValidationError(f"{label} wajib teks tanpa spasi tepi.")
    return ac.text(value, label, 100)


def _amount(value: Any, *, signed: bool = False) -> int:
    if not isinstance(value, str):
        raise ac.ValidationError("Nominal wajib teks desimal presisi, bukan float.")
    if value.startswith("-"):
        if not signed:
            raise ac.ValidationError("Debit dan kredit tidak boleh negatif.")
        amount = ac.money(value[1:], positive=False)
        if not amount:
            raise ac.ValidationError("Nol negatif tidak diterima.")
        return -amount
    return ac.money(value, positive=False)


def _rows(value: Any, label: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or len(value) > 2000 or any(not isinstance(x, dict) for x in value):
        raise ac.ValidationError(f"{label} wajib daftar objek, maksimal 2000.")
    return value


def _unique(rows: list[dict[str, Any]], label: str) -> None:
    ids: set[str] = set()
    for row in rows:
        key = _identity(row.get("source_id"), "ID sumber " + label)
        if key in ids:
            raise ac.ValidationError(
                f"ID sumber {label} berulang: {key}; periksa duplikat atau konflik payload."
            )
        ids.add(key)


def reconcile(fixture: dict[str, Any]) -> dict[str, Any]:
    """Reconcile only supplied records; never infer source completeness or post.

    Account balances use debit-minus-credit, beginning with one explicit opening.
    Comparative records are controls, never additional journal postings.
    """
    try:
        return _reconcile(fixture)
    except (ac.ValidationError, TypeError, ValueError, KeyError, OverflowError, RecursionError) as exc:
        return {
            "status": "rejected",
            "issues": [{"code": "invalid_evidence", "message": str(exc)}],
            "history_completeness": "unknown",
            "posting_performed": False,
        }


def _reconcile(fixture: dict[str, Any]) -> dict[str, Any]:
    if (
        not isinstance(fixture, dict)
        or fixture.get("format") != FORMAT
        or fixture.get("source_system") != "synthetic"
    ):
        raise ac.ValidationError("Hanya struktur bukti sintetis yang diterima.")
    _only_keys(
        fixture,
        {
            "format",
            "source_system",
            "source_company",
            "opening_date",
            "opening",
            "periods",
            "journals",
            "comparisons",
            "asset_evidence",
        },
        "fixture",
    )
    company = _identity(fixture.get("source_company"), "Perusahaan sumber sintetis")
    raw = json.dumps(
        fixture, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()
    if len(raw) > 1024 * 1024:
        raise ac.ValidationError("Bukti sintetis maksimal 1 MiB.")
    periods = _rows(fixture.get("periods"), "Periode")
    openings = _rows(fixture.get("opening"), "Saldo awal")
    journals = _rows(fixture.get("journals"), "Jurnal")
    controls = _rows(fixture.get("comparisons"), "Pembanding akun")
    for records, allowed, label in (
        (
            periods,
            {"source_id", "start", "end", "expected_journal_count", "expected_debit", "expected_credit"}
            | META,
            "periode",
        ),
        (openings, {"account", "debit_minus_credit"} | META, "saldo awal"),
        (journals, {"source_id", "date", "scope", "lines"} | META, "jurnal"),
        (controls, {"source_id", "account", "date", "closing_debit_minus_credit"} | META, "pembanding akun"),
    ):
        for record in records:
            _only_keys(record, allowed, label)
    if not periods or not openings:
        raise ac.ValidationError("Periode dan saldo awal eksplisit wajib disertakan.")
    for records, label in ((periods, "periode"), (journals, "jurnal"), (controls, "pembanding")):
        _unique(records, label)
    for records in (periods, openings, journals, controls):
        for record in records:
            if "source_company" in record and record["source_company"] != company:
                raise ac.ValidationError("Perusahaan sumber record berbeda dari fixture.")
            if "source_system" in record and record["source_system"] != "synthetic":
                raise ac.ValidationError("Record bukan sumber sintetis.")
    issues: list[dict[str, Any]] = []

    def issue(code: str, message: str, **details: Any) -> None:
        issues.append({"code": code, "message": message, **details})

    boundaries = []
    for p in periods:
        start, end = ac.iso_date(p.get("start")), ac.iso_date(p.get("end"))
        if start > end:
            raise ac.ValidationError("Tanggal awal periode melebihi akhir.")
        count = p.get("expected_journal_count")
        if type(count) is not int or not 0 <= count <= 2000:
            raise ac.ValidationError("Jumlah kontrol jurnal harus bilangan bulat nonnegatif.")
        boundaries.append((start, end, p))
    boundaries.sort(key=lambda x: x[0])
    for previous, current in zip(boundaries, boundaries[1:], strict=False):
        next_day = date.fromisoformat(previous[1]) + timedelta(days=1)
        if date.fromisoformat(current[0]) != next_day:
            issue(
                "period_overlap" if current[0] <= previous[1] else "period_gap",
                "Periksa rentang periode yang bertumpuk atau terputus.",
                previous=previous[2]["source_id"],
                current=current[2]["source_id"],
            )
    opening_date = ac.iso_date(fixture.get("opening_date"))
    if date.fromisoformat(opening_date) + timedelta(days=1) != date.fromisoformat(boundaries[0][0]):
        issue(
            "opening_boundary",
            "Saldo awal harus bertanggal sehari sebelum periode pertama.",
            opening_date=opening_date,
            first_period=boundaries[0][0],
        )
    current_balances: dict[str, int] = {}
    for row in openings:
        account = _identity(row.get("account"), "Akun saldo awal")
        if account in current_balances:
            raise ac.ValidationError(f"Akun saldo awal berulang: {account}.")
        current_balances[account] = _amount(row.get("debit_minus_credit"), signed=True)
    if sum(current_balances.values()):
        issue(
            "opening_unbalanced",
            "Total debit-kredit saldo awal tidak nol; periksa cakupan akun.",
            difference_minor=sum(current_balances.values()),
        )
    by_period: dict[str, list[tuple[dict[str, Any], list[tuple[str, int, int]]]]] = {
        p["source_id"]: [] for _, _, p in boundaries
    }
    for j in journals:
        when = ac.iso_date(j.get("date"))
        scope = j.get("scope", "period")
        if scope not in {"period", "pre_opening_evidence"}:
            raise ac.ValidationError("Scope jurnal harus period atau pre_opening_evidence.")
        if scope == "pre_opening_evidence" and when > opening_date:
            raise ac.ValidationError("Bukti sebelum saldo awal tidak boleh bertanggal setelah saldo awal.")
        lines = _rows(j.get("lines"), "Baris jurnal")
        if len(lines) < 2:
            raise ac.ValidationError(f"Jurnal {j['source_id']} wajib minimal dua baris.")
        parsed = []
        for n, line in enumerate(lines, 1):
            try:
                _only_keys(line, {"account", "debit", "credit"} | META, "baris jurnal")
                if "source_company" in line and line["source_company"] != company:
                    raise ac.ValidationError("Perusahaan sumber baris berbeda dari fixture.")
                if "source_system" in line and line["source_system"] != "synthetic":
                    raise ac.ValidationError("Baris bukan sumber sintetis.")
                account = _identity(line.get("account"), "Akun jurnal")
                debit, credit = _amount(line.get("debit")), _amount(line.get("credit"))
            except ac.ValidationError as exc:
                raise ac.ValidationError(f"Jurnal {j['source_id']} baris {n}: {exc}") from None
            if (debit > 0) == (credit > 0):
                raise ac.ValidationError(f"Jurnal {j['source_id']} baris {n} wajib tepat satu sisi positif.")
            parsed.append((account, debit, credit))
        debit_total, credit_total = sum(x[1] for x in parsed), sum(x[2] for x in parsed)
        if debit_total != credit_total:
            issue(
                "journal_unbalanced",
                "Periksa baris debit dan kredit jurnal sumber.",
                journal_id=j["source_id"],
                date=when,
                debit_minor=debit_total,
                credit_minor=credit_total,
            )
        if scope == "pre_opening_evidence":
            continue  # Evidence for asset history, never add again to opening.
        matches = [p for start, end, p in boundaries if start <= when <= end]
        if len(matches) != 1:
            issue(
                "journal_outside_or_overlap",
                "Tanggal jurnal tidak masuk tepat satu periode; periksa cakupan atau scope pre-opening.",
                journal_id=j["source_id"],
                date=when,
            )
            continue
        by_period[matches[0]["source_id"]].append((j, parsed))
    control_map: dict[tuple[str, str], dict[str, Any]] = {}
    for c in controls:
        account, cutoff = _identity(c.get("account"), "Akun pembanding"), ac.iso_date(c.get("date"))
        k = account, cutoff
        if k in control_map:
            raise ac.ValidationError(f"Pembanding akun {account} tanggal {cutoff} berulang.")
        control_map[k] = c
    outputs = []
    for start, end, p in boundaries:
        group = by_period[p["source_id"]]
        debit = sum(line[1] for _, lines in group for line in lines)
        credit = sum(line[2] for _, lines in group for line in lines)
        expected_debit, expected_credit = _amount(p.get("expected_debit")), _amount(p.get("expected_credit"))
        if len(group) != p["expected_journal_count"]:
            issue(
                "period_journal_count",
                "Jumlah jurnal berbeda dari kontrol yang disediakan.",
                period_id=p["source_id"],
                expected=p["expected_journal_count"],
                actual=len(group),
            )
        if (debit, credit) != (expected_debit, expected_credit):
            issue(
                "period_journal_totals",
                "Total debit/kredit periode berbeda dari kontrol yang disediakan.",
                period_id=p["source_id"],
                expected_debit_minor=expected_debit,
                actual_debit_minor=debit,
                expected_credit_minor=expected_credit,
                actual_credit_minor=credit,
            )
        for _, parsed_lines in group:
            for account, dr, cr in parsed_lines:
                if account not in current_balances:
                    issue(
                        "opening_account_missing",
                        "Saldo awal akun tidak disediakan; jangan asumsikan nol.",
                        period_id=p["source_id"],
                        account=account,
                    )
                    continue
                current_balances[account] += dr - cr
        period_accounts = set(current_balances) | {a for a, d in control_map if d == end}
        account_results = []
        for account in sorted(period_accounts):
            control = control_map.get((account, end))
            if control is None or account not in current_balances:
                issue(
                    "account_control_missing",
                    "Lengkapi saldo awal dan pembanding akun pada tanggal ini.",
                    period_id=p["source_id"],
                    account=account,
                    date=end,
                )
                continue
            expected = _amount(control.get("closing_debit_minus_credit"), signed=True)
            actual = current_balances[account]
            if actual != expected:
                issue(
                    "account_balance_mismatch",
                    "Telusuri jurnal dan pemetaan akun untuk selisih.",
                    period_id=p["source_id"],
                    comparison_id=control["source_id"],
                    account=account,
                    date=end,
                    expected_minor=expected,
                    actual_minor=actual,
                    difference_minor=actual - expected,
                )
            account_results.append({"account": account, "expected_minor": expected, "actual_minor": actual})
        outputs.append(
            {
                "period_id": p["source_id"],
                "start": start,
                "end": end,
                "journal_count": len(group),
                "debit_minor": debit,
                "credit_minor": credit,
                "accounts": account_results,
            }
        )
    extra = [(account, cutoff) for account, cutoff in control_map if cutoff not in {x[1] for x in boundaries}]
    for account, cutoff in extra:
        issue(
            "comparison_outside_period",
            "Tanggal pembanding tidak sama dengan akhir periode yang dideklarasikan.",
            account=account,
            date=cutoff,
        )
    asset = fixture.get("asset_evidence")
    asset_result: dict[str, Any] | None = None
    if isinstance(asset, dict):
        if "journals" in asset:
            raise ac.ValidationError(
                "Jurnal aset harus berasal dari daftar jurnal bersama, bukan salinan terpisah."
            )
        _only_keys(asset, {"assets", "events", "comparisons"}, "bukti aset")
        for records, allowed, label in (
            (
                _rows(asset.get("assets"), "Aset"),
                {"source_id", "gross_account", "accumulated_account"} | META,
                "aset",
            ),
            (
                _rows(asset.get("events"), "Peristiwa aset"),
                {"source_id", "asset_id", "kind", "date", "gross_delta", "accumulated_delta", "journal_id"}
                | META,
                "peristiwa aset",
            ),
            (
                _rows(asset.get("comparisons"), "Pembanding aset"),
                {"asset_id", "date", "gross", "accumulated", "net"} | META,
                "pembanding aset",
            ),
        ):
            for record in records:
                _only_keys(record, allowed, label)
    if not isinstance(asset, dict):
        issue(
            "asset_evidence_missing",
            "Lampirkan bukti register/peristiwa aset sintetis untuk pemeriksaan nilai buku.",
        )
    elif any(x["code"] == "journal_unbalanced" for x in issues):
        issue("asset_evidence_unverifiable", "Jurnal sumber tidak seimbang; pemeriksaan aset dilewati.")
    else:
        asset_result = asset_history_preflight.preflight(
            {
                **asset,
                "format": asset_history_preflight.FORMAT,
                "source_system": "synthetic",
                "source_company": company,
                "journals": journals,
            }
        )
        # Match asset controls to same GL at each declared period end, with explicit
        # gross debit-positive and accumulated credit-positive signs.
        snapshots = {(x["asset_id"], x["date"]): x for x in asset_result["comparisons"]}
        for c in asset_result["comparisons"]:
            if c["status"] != "matched":
                issue(
                    "asset_control_" + c["status"],
                    "Periksa bukti peristiwa, jurnal dan nilai buku aset.",
                    asset_id=c["asset_id"],
                    date=c["date"],
                    details=c,
                )
        assets = asset.get("assets", [])
        for _, end, p in boundaries:
            relevant = [snapshots.get((a["source_id"], end)) for a in assets]
            if any(x is None for x in relevant):
                issue(
                    "asset_period_control_missing",
                    "Pembanding tiap aset diperlukan pada akhir periode.",
                    period_id=p["source_id"],
                    date=end,
                )
                continue
            agg: dict[str, int] = {}
            for a, snap in zip(assets, relevant, strict=True):
                assert snap is not None
                agg[a["gross_account"]] = (
                    agg.get(a["gross_account"], 0) + snap["source_expected"]["gross_minor"]
                )
                agg[a["accumulated_account"]] = (
                    agg.get(a["accumulated_account"], 0) - snap["source_expected"]["accumulated_minor"]
                )
            for account, asset_total in agg.items():
                control = control_map.get((account, end))
                if control is None:
                    issue(
                        "asset_gl_control_missing",
                        "Pembanding akun neraca aset belum disediakan.",
                        period_id=p["source_id"],
                        account=account,
                        date=end,
                    )
                    continue
                gl_total = _amount(control.get("closing_debit_minus_credit"), signed=True)
                if asset_total != gl_total:
                    issue(
                        "asset_gl_mismatch",
                        "Total register aset berbeda dari kontrol akun; periksa cakupan/alokasi.",
                        period_id=p["source_id"],
                        account=account,
                        date=end,
                        asset_minor=asset_total,
                        gl_minor=gl_total,
                        difference_minor=asset_total - gl_total,
                    )
    incomplete_codes = {
        "period_gap",
        "period_overlap",
        "opening_boundary",
        "opening_account_missing",
        "account_control_missing",
        "asset_evidence_missing",
        "asset_evidence_unverifiable",
        "asset_period_control_missing",
        "asset_gl_control_missing",
        "asset_control_incomplete",
        "comparison_outside_period",
        "journal_outside_or_overlap",
    }
    status = (
        "mismatch"
        if any(x["code"] not in incomplete_codes for x in issues)
        else "incomplete"
        if issues
        else "matched_supplied"
    )
    return {
        "format": FORMAT,
        "source_company": company,
        "content_sha256": hashlib.sha256(raw).hexdigest(),
        "status": status,
        "periods": outputs,
        "asset_evidence": asset_result,
        "issues": issues,
        "history_completeness": "unknown",
        "source_binding_verified": False,
        "posting_performed": False,
        "limitations": [
            "Kelengkapan periode dan sumber tidak dibuktikan hanya dengan jumlah dan total yang diberikan.",
            "Saldo awal adalah otoritas snapshot; bukti sebelum saldo awal tidak dihitung ulang atau direkonsiliasi penuh terhadapnya.",
            "Saldo per akun/periode adalah agregat, tidak membuktikan tanggal dan rincian setiap baris identik.",
            "Tidak membaca workbook atau membuktikan sel berasal dari bytes sumber; label synthetic bukan verifikasi data.",
        ],
    }
