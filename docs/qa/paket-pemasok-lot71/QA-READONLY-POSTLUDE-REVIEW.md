# Independent functional read postlude

Owner: `qa_read72_close`; root remains sole integration/release owner.

Verdict: **PASS_WITH_UNOBSERVED_READ_TAIL** for the scoped functional
read acceptance only. The original desktop `FAIL_STOP_RECONCILE` remains
unchanged and is not a strict-observability PASS. Root confirmed complete-request
reconciliation is a new local harness assertion, not a required platform check.
This review does not waive any platform, financial, rollback, or release gate.

Inputs are the FINAL saved synthetic Chrome 151 receipts after teardown in
`browser/qa-final-lot72-readonly-5a-reconnect-{390,1366}/`, runtime source
`e68a8e0aada7f1148cb3d73db56bc1100c7478728fa1a535455164062bc9ae5c`.
No browser, database, network, financial request, or hosted operation was run in
this review. No original receipt or screenshot was rewritten.

| Evidence | 390 | 1366 |
| --- | --- | --- |
| Completed browser responses, uniquely ID/method/URL/status matched | 27 | 27 |
| Final origin responses | 27 | 28 |
| Current document GET completed/200 | yes | yes |
| Current history GET completed/200 | yes | yes |
| Business/API POST | 0 | 0 |
| External/blocked/page-error/WebSocket/intents | 0 | 0 |
| Unobserved browser reads | 0 | 2 |
| Known self-signed fixture TLS handshake observations | 27 | 28 |

Both saved screenshots were visually reviewed: document KP-2026-9 is Dihapus,
history versions 3/2/1 remain visible, and Ubah/Hapus are held with explicit
reasons. Detail and history GET responses were genuinely finished in both widths;
this is not inferred from the screenshot alone. No pixel/performance, keyboard,
Safari, hosted, or broader financial regression claim is added here.

The desktop tail consists only of this fixture's own GET history route:
`/api/v1/inventory/lot-conversions/documents/7b3ed117-2885-464a-8683-d445b6c3ac17/history`.
One event is `net::ERR_ABORTED`; one remains pending without an observed status.
**Pending remains pending**, including after close; it is not relabeled canceled.
Both share the exact URL hash of the completed own history read.

Final origin tail ID `3328981831929a281125328835959686` is GET/200,
`delivered:true`, at that same URL hash. It has no observed browser response ID;
server delivery does not prove browser consumption. Owned context/proxy resources
are fully closed in the receipt. The earlier reconciliation snapshot counted 27
origins; the final receipt and RPC contain 28. Static review places reconciliation
before `Browser.__exit__()`/transport teardown, explaining the evidence lifecycle
gap without establishing a product failure. No broader request is excluded.

Pure validator:
`tests/supplier_money71/independent_browser/readonly_postlude_review.py`.
It rejects unknown paths, other-document scope, financial POST, response mismatch,
unknown proxy error, unfinished observed response, non-200 origin tail, and
unclosed owned resources. It retains known fixture TLS observations explicitly.
Run with `python3 -B tests/supplier_money71/independent_browser/readonly_postlude_review.py`.
The actual two receipts passed; five negative guards passed (business POST,
other document, origin tail 503, unknown path, unclosed context). The validator
only reads files, produces stdout, and never imports the runtime/browser harness.

Immutable input SHA256:

- 390 receipt: `4ffc2fa2c4dfa1737a6b8eabd04fec6c1909c2d57b67eb926f622e3e26e0a10b`
- 1366 receipt: `553fbad0713992b3d35a0ef15535ee972f27d94d6e818db3884a9b93fba44b85`
- 390 screenshot: `f71517677410f5f9fc70368ae8fee1765039ab51ecb2d10433371c03f6eeed39`
- 1366 screenshot: `b7fac75037e7fa91cdccd661db6e1059be17a78c9be852bf2a901a7839a650d3`

Backlog: capture request lifecycle timestamps and a frozen after-drain postlude
for future harness runs; classify aborted reads separately without erasing pending
reads or weakening any business-write/network guard. Existing financial cases
must not be replayed just to repair an observability receipt.
