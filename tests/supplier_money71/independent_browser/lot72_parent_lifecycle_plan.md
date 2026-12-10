# Prepared actual-browser lot72 lifecycle — not executed by the author

One parent, three UI commands and three unique request/event ACKs:

1. At 1366 px: one raw kg from A 0.5 + B 0.5 → main 0.67 kg and side
   0.1 kg. Side book value and operational side allocation are both explicit 0,
   with both allocation bases filled through the form. Server main book value
   must be 600000 minor and operational main cost 625000 minor.
2. At 390 px: Ubah from that detail, retaining original date/document, remove B
   and set A to 1 kg. Main/side quantities and side values remain unchanged.
   Server main book value stays 600000; operational cost becomes 600000.
3. Hapus that same parent once, at 1366 px by default (390 is an explicit runner
   option). Original history remains, revisions become 1/2/3. No second delete.

The same account 1300 is used for source and outputs. **Zero new journal
headers is correct**; final count remains the fresh baseline 78. Original
journal/line digests and GL are checked unchanged after every stage. Canonical
stock/value and current public lot A/B capacity must return exactly to baseline.
The calibrated raw baseline is 8 kg because another active conversion already
used 2; it is read again and a mismatch stops execution, never reseeds it.

Selectors were checked against `App.tsx`, `LotAllocationEditor.tsx`, shared
`SearchSelect`, and the existing closed `Browser(module='lot72')`. The script
uses those real entry points. It neither mocks HTTP nor changes SQL, runtime,
permissions, price policy, or data before authorization. Every business POST
except preview and exactly three armed apply commands is denied before transport;
cancel/recovery POST is forbidden. Filled Batal is tested before the first apply.

ACKs are persisted to both browser intents and the aggregate report before any
navigation/history/GET can fail. Unknown outcomes stop; the script has no automatic
resume, POST retry or cleanup. Known receipts are verified again only via GET.

The independent oracle uses a genuine existing pilot A connection to this same
fixture, TLS verify-full, `default_transaction_read_only=on`, explicit READ ONLY
transaction and bounded query timeout. It does not use the older independent
`read_only.py`, which points to a different database. No direct/private writer
or role switch is used. All connections are closed after the read.

The runner explicitly adds `strict_origin71.observe_requests`,
`reconcile_requests`, and `classify_blocked_browser_attempts`. All 403 attempts
remain recorded. Only the helper's already-known denied background signatures
are classified as such; unknown/application attempts, blocked page requests,
websockets or unmatched browser→HTTP responses remain failures. This is a new
runner guard, not a claim that the older financial runner called the classifier.
One context keeps width 1366/theme fixed for transport correlation; actual resized
viewport is separately recorded in each case and screenshot/geometry assertion.

Root's authorized fresh runtime: source
`fa0727899d7598897dba7499130791cd9aa2cfa73aaf3d2e1c87d372678f7131`,
module `9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741`,
database `lajur_lot72_3a1cf21d19ea145f`. The executor must verify these again.

After root GO, the independent QA owner may run this **once**, with its approved
Python/Playwright environment and `PYTHONPATH=tests/supplier_money71`:

```text
python tests/supplier_money71/independent_browser/lot72_parent_lifecycle_prepared.py --execute-reviewed --expected-runtime-source fa0727899d7598897dba7499130791cd9aa2cfa73aaf3d2e1c87d372678f7131
```

Without `--execute-reviewed`, no browser/runtime/database operation is started.
Existing output folders/receipts prevent rerunning an uncertain lifecycle.
The author has not executed/imported this script or started the stopped runtime.
Limitations: Chromium fixture only, not hosted Beta, WebKit, performance, or
general tenant/concurrency coverage (those remain separate QA evidence).
