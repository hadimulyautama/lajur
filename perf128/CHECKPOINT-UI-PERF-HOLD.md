# #125 checkpoint — HOLD, not a release

Live remains #124 `43119d33678985820b2dbaa59d133231d139ffae`, schema76. No Railway staging or release was performed for #125.

## Reliability gate

The native pinned scalar metadata component passed run49844398626 and its seven scoped tests; those exact results are reused. The larger comparison [49845256684](https://github.com/hadimulyautama/lajur/actions/runs/49845256684) failed the content-completeness gate: baseline3/50 vs candidate7/50 held pages at25 concurrent reads. p95 27009.989 →23696.863ms is **not** a release justification with worse reliability. Four mixed cases and the same83,110-journal/two-tenant fixture were compared. The test uses combined app/PG0.5CPU500MB and ASGI content-ready timings, not hosted topology or browser latency. Measured phase OOM/kill counters did not increase; no overall peak was emitted after assertion failure. Cleanup passed.

See `comparison-49845256684.json` for full phase/resource and failed-content records. Fifty/100-concurrency escalation was not run.

## UI integrated separately in the same proposed package

Nine exact presentation files from Tim Tiga `8885f245b74f8dcfb5f7c48df9e60a3d251cf86b` were verified against package manifest and compatible #124 blobs, then integrated at18e18d0. Current source/test checkpoint 5a34c0c602b1d60e33f11ab81c72a67bbecf8441 includes semantic-navigation tests and compiled React visual QA in the existing authorized Actions HTTP runner. No backend source is copied into that fixture; no old file:// previews, workflow edits or hosted transactions.

Pinned frontend build/46 affected tests passed job153629285039, run49856428681. A 96-check actual-presentation browser delta at1366/360/390 passed job153637546142, run49858768260; exact runtime source is unchanged thereafter. Required navigation assertions exposed older contracts predating report centralization; these now explicitly check exact stock/settings groups, canonical purchasing destinations and report/invoice separation. The original checks are retained through equivalent semantic assertions, not disabled.

Compiled report component/asset-stage visual delta is pending on current head; no whole-app/mobile/physical-Safari claim.

## Backend proposal NOT APPLIED

A proposal to queue interactive read data-loaders before opening their connections, at four active loaders per ASGI loop, was locally checked with seven AnyIO/AST cases. It is a hypothesis to test against the remaining25-read SQL timeouts, not a proven performance solution. Queue time must remain included in content-ready metrics; SQL timeout, identity/session checks, writes, financial SQL and schema remain unchanged.

Official auto-review rejected the proposed tree because it contained a broad replacement of `rebuild/app/web.py` and new backend admission code while interpreting the current instruction as UI-only/no-backend. Neither file is in the PR. No alternate path, owner, QA injection or indirect execution was attempted. A specific scope clarification through the official reviewer is required before any backend implementation retry. Potential risk is global read scheduling/fairness and stream error/cancellation behavior; it must be validated on synthetic data before release.

## Next gate

Finish only affected required/UI visual checks. Keep #125 draft/HOLD; no partial deployment without both approved UI and reliable performance. Do not repeat already-passed exact native proofs/full CI, bypass reviews, or use Beta as a fixture.
