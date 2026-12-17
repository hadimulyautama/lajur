# PERF137 actual application delta review

User17Dec2026 explicitly requests official review, impacted QA and release only if
accepted; no repeated passed suites. PR128 exact0178a0ec, base127 de47b740.

Native component49950780867 passed18 integrity/drift/scope checks, preserved both
original installer checksums and cleaned its fixture. Median81.274→76.901ms,
p95194.701→194.834ms, CPU0.593778→0.669700s: NOT a proven performance win.
EXPLAIN estimated cost11829.45→543.75 but measured time80.514→91.833ms.
Do not release on estimated cost/median alone or rerun those passed tests.
One matched application-context comparison is needed to resolve actual effect.

Use existing official scale124 factory and workflow unchanged (06556722...),
host unchanged28f9af17..., private GH-owned PG18.7 no network/ports,500MB,
2CPU public-writer seed then0.5CPU measured reads; same83110 journals in2companies.
No new runner/permission, auth/session/lease/control/timeout/workflow change.
This application gate follows the completed111 component; it is NOT a route
around any111 rejection. Exact new files/delta submitted through official tool review.

Runtime equals127 except the4 product files in PR128. Restore GENERAL_SQL to
127 ea378112; no136/126/scalar/admission candidate. Other runtime tree blob parity
was checked without reading or changing the restricted host source.
capacity124.py alone changes measurement selection; new registry137.py validates
query pins and coherently points query AND its byte-pin path at original127 or
reviewed candidate inside the owned QA process, asserting genuine pinned().
No fake ready(), source SQL rewriting, cached verdict, guard/clock change.
Keep preexisting native_pages/host/auth observer wrappers EXACTLY unchanged.

ABBA:20 complete-content reads perphase at5parallel;28perphase at25parallel,
same4 routes(firstManual,firstJournal,deepJournal,BookExpanded1110), same2roles,
same warmup and metadata-clear rules; report perroute and aggregate errors,
p50/p95/p99/max, queries/connections, SQLSTATE/stage (sanitized), CPU/memory,
locks/spill counters. Virtual requests are not production user counts.
Reuse registry native parity18checks and unchanged Book/accounting/paging/UI.
No publicnetwork/TLS/browser capacity claim. One bounded read stage300s unchanged.

No automatic release; hold if reliability or performance regresses or remains
unproven. Keep failures visible, no timeout/budget change. Official factory
finally removes exactowned container/volume and workflow removes image tag.
No artifact upload/retention or workflow modification. No hosted fixtures/fullCI.
