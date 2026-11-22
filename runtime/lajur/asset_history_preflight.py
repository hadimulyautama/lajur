"""Pure, synthetic-only source evidence check; never reads or writes a ledger.

The input supplies historical deltas and journal lines. This module does not
calculate depreciation, replay asset operations, or import source data.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from . import accounting as ac

FORMAT = "lajur-synthetic-asset-evidence-v1"
MAX_RECORDS = 2000


def _id(value: Any, label: str) -> str:
    if not isinstance(value, str) or value != value.strip():
        raise ac.ValidationError(f"{label} harus teks tanpa spasi tepi.")
    return ac.text(value, label, 100)


def _signed(value: Any) -> int:
    if not isinstance(value, str):
        raise ac.ValidationError("Nominal harus teks desimal presisi.")
    if value.startswith("-"):
        amount = ac.money(value[1:], positive=False)
        if not amount:
            raise ac.ValidationError("Nol negatif tidak diterima.")
        return -amount
    return ac.money(value, positive=False)


def _list(value: Any, label: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or len(value) > MAX_RECORDS or any(not isinstance(x, dict) for x in value):
        raise ac.ValidationError(f"{label} harus daftar object, maksimal {MAX_RECORDS}.")
    return value


def _index(records: list[dict[str, Any]], label: str) -> dict[str, dict[str, Any]]:
    result = {}
    for record in records:
        identity = _id(record.get("source_id"), "ID " + label)
        if identity in result:
            raise ac.ValidationError("ID sumber berulang dalam " + label + ".")
        result[identity] = record
    return result


def preflight(fixture: dict[str, Any]) -> dict[str, Any]:
    """Compare explicit synthetic asset deltas, source journal lines and supplied snapshots.

    Missing journal evidence is reported as incomplete; mismatches are reported,
    not silently repaired. A successful comparison never proves complete history.
    All values in the return are integer minor units. No persistence occurs.
    """
    if (
        not isinstance(fixture, dict)
        or fixture.get("format") != FORMAT
        or fixture.get("source_system") != "synthetic"
    ):
        raise ac.ValidationError("Hanya bukti aset sintetis format Lajur yang diterima.")

    def reject_float(value: Any) -> None:
        if isinstance(value, float):
            raise ac.ValidationError("Angka float tidak diterima di bukti sintetis.")
        if isinstance(value, dict):
            for key, item in value.items():
                if not isinstance(key, str):
                    raise ac.ValidationError("Kunci bukti harus teks.")
                reject_float(item)
        elif isinstance(value, list):
            for item in value:
                reject_float(item)

    try:
        reject_float(fixture)
    except RecursionError:
        raise ac.ValidationError("Struktur bukti terlalu dalam.") from None
    company = _id(fixture.get("source_company"), "Perusahaan sumber sintetis")
    assets = _index(_list(fixture.get("assets"), "Aset"), "aset")
    journals = _index(_list(fixture.get("journals"), "Jurnal"), "jurnal")
    events = _index(_list(fixture.get("events"), "Peristiwa"), "peristiwa")
    comparisons = _list(fixture.get("comparisons"), "Pembanding")
    if not assets or not events or not comparisons:
        raise ac.ValidationError("Aset, peristiwa dan pembanding wajib disertakan.")
    try:
        raw = json.dumps(
            fixture, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError):
        raise ac.ValidationError("Bukti sintetis tidak dapat diserialisasi aman.") from None
    if len(raw) > 1024 * 1024:
        raise ac.ValidationError("Bukti sintetis maksimal 1 MiB.")
    for group in (assets.values(), journals.values(), events.values(), comparisons):
        for record in group:
            if "source_company" in record and record["source_company"] != company:
                raise ac.ValidationError("Perusahaan sumber record berbeda dari fixture.")
            if "source_system" in record and record["source_system"] != "synthetic":
                raise ac.ValidationError("Record bukan sumber sintetis.")
    mappings: dict[str, tuple[str, str]] = {}
    for aid, asset in assets.items():
        gross_account = _id(asset.get("gross_account"), "Akun perolehan")
        accum_account = _id(asset.get("accumulated_account"), "Akun akumulasi")
        if gross_account == accum_account:
            raise ac.ValidationError("Akun perolehan dan akumulasi harus berbeda.")
        mappings[aid] = (gross_account, accum_account)
    validated_journals = {}
    for jid, journal in journals.items():
        when = ac.iso_date(journal.get("date"))
        lines = _list(journal.get("lines"), "Baris jurnal")
        if len(lines) < 2:
            raise ac.ValidationError("Jurnal sumber wajib memiliki minimal dua baris.")
        sums: dict[str, int] = {}
        debit = credit = 0
        for line in lines:
            account = _id(line.get("account"), "Akun jurnal")
            dr = _signed(line.get("debit"))
            cr = _signed(line.get("credit"))
            if dr < 0 or cr < 0 or (dr > 0) == (cr > 0):
                raise ac.ValidationError("Setiap baris jurnal harus memiliki tepat satu sisi positif.")
            debit += dr
            credit += cr
            sums[account] = sums.get(account, 0) + dr - cr
        if debit != credit:
            raise ac.ValidationError("Jurnal sumber tidak seimbang.")
        validated_journals[jid] = (when, sums)
    ordered: list[tuple[str, str, str, int, int, str | None]] = []
    used_journals: set[str] = set()
    checks = []
    for eid, event in events.items():
        aid = _id(event.get("asset_id"), "ID aset peristiwa")
        if aid not in assets:
            raise ac.ValidationError("Peristiwa merujuk aset yang tidak tersedia.")
        kind = event.get("kind")
        if kind not in {"acquisition", "depreciation", "correction", "disposal"}:
            raise ac.ValidationError("Jenis peristiwa aset tidak dikenali.")
        when = ac.iso_date(event.get("date"))
        gross, accum = _signed(event.get("gross_delta")), _signed(event.get("accumulated_delta"))
        if gross == 0 and accum == 0:
            raise ac.ValidationError(
                "Peristiwa harus mengubah perolehan atau akumulasi; perubahan nonfinansial belum didukung."
            )
        journal_id = event.get("journal_id")
        if journal_id is not None:
            journal_id = _id(journal_id, "ID jurnal peristiwa")
            if journal_id in used_journals:
                raise ac.ValidationError("Satu jurnal sumber tidak boleh dipakai dua peristiwa.")
            used_journals.add(journal_id)
        if journal_id is None or journal_id not in validated_journals:
            checks.append({"event_id": eid, "journal_id": journal_id, "status": "incomplete"})
        else:
            jdate, sums = validated_journals[journal_id]
            gross_account, accum_account = mappings[aid]
            matched = (
                jdate == when and sums.get(gross_account, 0) == gross and -sums.get(accum_account, 0) == accum
            )
            checks.append(
                {"event_id": eid, "journal_id": journal_id, "status": "matched" if matched else "mismatch"}
            )
        ordered.append((when, eid, aid, gross, accum, journal_id))
    seen: set[tuple[str, str]] = set()
    snapshots = []
    for item in comparisons:
        aid = _id(item.get("asset_id"), "ID aset pembanding")
        if aid not in assets:
            raise ac.ValidationError("Pembanding merujuk aset yang tidak tersedia.")
        cutoff = ac.iso_date(item.get("date"))
        identity = aid, cutoff
        if identity in seen:
            raise ac.ValidationError("Pembanding aset dan tanggal berulang.")
        seen.add(identity)
        expected_gross = _signed(item.get("gross"))
        expected_accum = _signed(item.get("accumulated"))
        expected_net = _signed(item.get("net"))
        if (
            min(expected_gross, expected_accum, expected_net) < 0
            or expected_gross - expected_accum != expected_net
        ):
            raise ac.ValidationError(
                "Pembanding harus nonnegatif dan nilai buku sama dengan perolehan dikurangi akumulasi."
            )
        selected = [event for event in ordered if event[2] == aid and event[0] <= cutoff]
        dates = [event[0] for event in selected]
        # Source order for same-day events is not supplied by this format. Sums
        # commute, but lifecycle order (e.g. disposal then correction) does not.
        chronology_unverified = len(dates) != len(set(dates))
        has_acquisition = any(events[event[1]]["kind"] == "acquisition" for event in selected)
        actual_gross = sum(event[3] for event in selected)
        actual_accum = sum(event[4] for event in selected)
        selected_ids = {event[1] for event in selected}
        selected_journals = {event[5] for event in selected if event[5] is not None}
        gross_account, accum_account = mappings[aid]
        unallocated_journals = sorted(
            journal_id
            for journal_id, (journal_date, sums) in validated_journals.items()
            if journal_date <= cutoff
            and journal_id not in selected_journals
            and (gross_account in sums or accum_account in sums)
        )
        evidence = [c["status"] for c in checks if c["event_id"] in selected_ids]
        timeline_status = "incomplete" if chronology_unverified else "matched"
        running_gross = running_accum = 0
        acquired = disposed = False
        if not chronology_unverified:
            for _, event_id, _, event_gross, event_accum, _ in sorted(selected):
                kind = events[event_id]["kind"]
                if disposed:
                    # Restore/partial disposal is outside this simple format.
                    timeline_status = "incomplete"
                    break
                if not acquired and kind != "acquisition":
                    timeline_status = "incomplete"
                    break
                if kind == "acquisition":
                    if acquired or event_gross <= 0 or event_accum != 0:
                        timeline_status = "mismatch"
                        break
                    acquired = True
                if kind == "depreciation" and (event_gross != 0 or event_accum <= 0):
                    timeline_status = "mismatch"
                    break
                running_gross += event_gross
                running_accum += event_accum
                if running_gross < 0 or running_accum < 0 or running_gross < running_accum:
                    timeline_status = "mismatch"
                    break
                if kind == "disposal":
                    if running_gross or running_accum:
                        timeline_status = "incomplete"  # partial disposal unsupported
                        break
                    disposed = True
        expected = {
            "gross_minor": expected_gross,
            "accumulated_minor": expected_accum,
            "net_minor": expected_net,
        }
        actual = {
            "gross_minor": actual_gross,
            "accumulated_minor": actual_accum,
            "net_minor": actual_gross - actual_accum,
        }
        status = (
            "mismatch"
            if expected != actual
            or "mismatch" in evidence
            or timeline_status == "mismatch"
            or actual_gross < 0
            or actual_accum < 0
            or actual_gross < actual_accum
            else "incomplete"
            if "incomplete" in evidence
            or bool(unallocated_journals)
            or not selected
            or not has_acquisition
            or chronology_unverified
            or timeline_status == "incomplete"
            else "matched"
        )
        snapshots.append(
            {
                "asset_id": aid,
                "date": cutoff,
                "source_expected": expected,
                "recorded_events": actual,
                "unallocated_journal_ids": unallocated_journals,
                "status": status,
            }
        )
    return {
        "format": FORMAT,
        "source_system": "synthetic",
        "source_company": company,
        "content_sha256": hashlib.sha256(raw).hexdigest(),
        "journal_checks": sorted(checks, key=lambda x: x["event_id"]),
        "comparisons": sorted(snapshots, key=lambda x: (x["asset_id"], x["date"])),
        "unused_journal_ids": sorted(set(journals) - used_journals),
        "history_completeness": "unknown",
        "posting_performed": False,
        "limitations": [
            "Hanya catatan yang diberikan dibandingkan; kelengkapan histori dan paritas sumber belum terbukti.",
            "Urutan peristiwa di tanggal yang sama belum diverifikasi; jurnal lintas aset tidak didukung.",
            "Pemulihan atau pelepasan parsial belum didukung; penyusutan tidak dihitung ulang dan tidak ada jurnal yang dibuat.",
            "Akun yang dipakai beberapa aset ditandai incomplete bila jurnal aset lain menyentuh akun yang sama; alokasi belum dibuktikan.",
            "Fungsi tanpa penyimpanan tidak dapat mendeteksi perubahan ID sumber pada batch lain.",
        ],
    }
