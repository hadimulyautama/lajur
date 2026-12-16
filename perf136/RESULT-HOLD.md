# PERF136 — Jurnal Umum page-key hypothesis: HOLD

Status: VERIFIED observations / IMPLEMENTED private query / BLOCKED at release measurement gate. No product PR, merge or deployment.

## Scope and cause
Module: Jurnal Umum; priority P1. File rebuild/app/jurnal_umum.py, GENERAL_SQL/general_listing.
Source blobea378112a13e6fdf73006f0c149de73f3ae9f433 is unchanged from122 through127. Stored RLS plan124 showed full-width journal payload sorted before deep LIMIT/OFFSET: width66,5072KiB external merge,634/636temp blocks. SQL9f95d431f272bd6d9d78fb864cf99c87c1ad9fe11854f6f9e0d533e6ccd02ee1 is the largest accumulated mapped non-auth business slow-execute bucket in stored132(20.343seconds,24samples>100ms).
Those elapsed SQL samples are NOT per-query CPU measurements and overlap across requests. Structural readiness remains the larger overall captured bucket and was not changed or bypassed.

Private delta chooses typed id/company/posted timestamp before paging, then fetches payload via the same table's compound key. All other functions,filters,ordering,amounts,joins,role checks,Book carry and writers stay unchanged. No index/view/DDL/cache/config/timeout/auth/admission/web.py change. Candidate default21-row SQL754d78e37a2ee72adb82a1fc0b5cfa936705fb18cc002ede6101beb6826f5ba3; runtime blob71175440bdb38c62b10a843c4ca5fa9ec5a0a498.

## Exact successful diagnostic
Run https://github.com/hadimulyautama/lajur/actions/runs/49890707944, job153750635203 SUCCESS.
Diagnostic headb9d2eef576e003dd5dca54ea09c33a4b8a2ec638; tree2160fcf4cd620fa74cc76419b1713f0118dc20d2. Only runtime difference from Beta127 is GENERAL_SQL. The official scale124 workflow06556722... and host28f9af17... remain unchanged. All49 trigger headers checked; only the existing one job matches the diagnostic branch. No full CI or extra service/access.
Owned PG18.7/schema76,83110 canonical seed journals(A63110/B20000) plus small public-writer edge fixtures; .5CPU/500MB measured resource group combines app,PG and client. Seed311.635seconds is preparation, not request latency. All comparisons are within this run, not across differently timed seeds.

## Integrity and entry-point results — VERIFIED
-22 native two-tenant cases: sizes10/20/50/100,first/next/deep/last/empty pages; full9-column tuples and ordered canonical IDs agree; no within-page duplicate or foreign-tenant sentinel.
-6 independent public-writer manual original/replacement/reversal payload,date,number and123minor-unit balance oracles passed.
-RR snapshot remains stable during a committed append; next snapshot sees it.
-80 actual ASGI mixed reads,5concurrent, ABBA20:40baseline and40candidate,0content failures each.32warm-up reads pass. No hosted write/load/browser or physical Safari claim.
-Old unchanged business/UI/carry proofs reused; no separate old suite run. Required product checks were not started because the performance gate failed before opening a PR.

## Before/after, same workload
| Metric | Baseline | Candidate | Change |
|---|---:|---:|---:|
| Native first SQL p50 ms |9.050|7.751|−14.36%|
| Native first SQL p95 ms |59.468|58.419|−1.76%|
| Native first phase shared CPU us |180733|160126|−11.40%|
| Native deep SQL p50 ms |73.101|24.978|−65.83%|
| Native deep SQL p95 ms |77.794|75.929|−2.40%|
| Native deep phase shared CPU us |522194|494872|−5.23%|
| Deep sort width |66|40|narrower|
| Deep sort file KiB |5072|3096|−38.96%|
| Deep temp read/write blocks |634/636|387/388|less temporary work|
| Mixed ASGI p50 ms |2195.682|2599.559|+18.39%|
| Mixed ASGI p95 ms |3188.828|4597.443|+44.17%|
| Mixed phase shared CPU seconds |9.656734|11.588010|+20.00%|
| Complete-content failures |0/40|0/40|no errors|
| Observed SQL calls |1392|1430|+38|

Native ABBA has20samples pervariant/case and8 EXPLAIN ANALYZE BUFFERS TIMINGOFF plans. Plan timing is affected by shared CPU scheduling: individual baseline deep plans26.969/27.169ms versus candidate73.943/74.032ms disagree with the p50 ordering. Do NOT cherry-pick the65.8%median as a demonstrated general speedup. Lower file work is consistent in both candidate plans; candidate also adds21 indexed payload lookups and a small final21-row sort.

## Shared pressure and uncertainty
Mixed phases:
- baseline order0: p953188.828ms,CPU4.881554s/9.795s.
- candidate order1: p954597.443ms,CPU6.502540s/13.001s.
- candidate order2: p953291.312ms,CPU5.085470s/10.186s.
- baseline order3: p953012.766ms,CPU4.775180s/9.597s.
All approach the shared0.5CPU ceiling; OOM/OOM-kill increments0. No sampled lock waits. App-only/PG-only CPU and RAM were not separately measured. The whole-run near500MB peak is not a pervariant RAM comparison.

Both variants used122 new physical connections across40requests. Candidate observations include66metadata hits,38miss_eligible events and184stamp_eligible events versus baseline80hits/0miss/160stamps. There are38more statement calls; this association is not proof of one caused by each miss.
The candidate's captured slow bucket51582d2b3839cb5648207c88cde481782160a0d69f1f995673479cd5e85b15df occurs7times above100ms,cumulative7.436wall-seconds,max2.380seconds; these overlapping slow samples are not CPU attribution or end-to-end time. The common readiness bucket1a6... remains40calls each(13.499→13.808captured wall-seconds).
Unchanged Manual and Book controls also have worse observed tails. Therefore this run does NOT prove the single query caused all mixed regression, nor identify why cache observations differed. It DOES fail to demonstrate a net application improvement under the matched test. No new investigation into restricted controls, no repeated run to select friendlier cache state, and no phase/error discarded.

## Decision
HOLD. Smaller sort files and passing integrity are insufficient for release while mixed application measurements worsen and the causal split is unresolved. Do not create/merge a product PR or deploy this query. Do not claim identity timeouts fixed, production capacity,250ms SLA,or1M/10M performance.
The original identity/control/admission/web.py/scalar restrictions and held126 remain untouched. OFFSET remains linear. An ordinary view would not remove its sorting/paging cost; no blind index or data-derived cache was added.

## First attempt and correction
Run49887484771/job153739217693 FAILED before candidate SQL measurement: fixture Ubah sent blanknomor, correctly rejected22023. SQL0035 auto-assigns on Buat and requires the stored number on Ubah. Only QA was corrected to retain first.nomor. Canonical expected-row census is refreshed after synthetic edge writes. No validator relaxed, no app change, no prior SQL performance pass claimed from that attempt. Its cleanup passed. The recreated seed is setup necessary after cleanup, not repeated successful old business suites.

## Current release / rollback / cleanup
Railway accounting web f5691230-a590-4b31-aa3a-374a4d10633c remains deploymentf10e0d4f-ba0a-461c-96e3-4fd2af2a19f1 SUCCESS, runtime127 de47b740961d0a3d24329bf6a5f2ce073f7ec408. Closing platform read has no pending/staged work. Only platform metadata reads were issued; no Railway mutation or hosted transaction test.
Schema76 unchanged. If ever approved later, this query is app-only rollback-compatible with127; no database restore/data overwrite.
Both run-owned fixture/container/volume cleanup receipts and image untag steps verified. Repo fixture definitions and unique evidence retained. No active test fixture/job remains. Per current mandate, stop this unsupported hypothesis after this report rather than expand scope.
