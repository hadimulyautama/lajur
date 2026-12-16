# Lease135 — one owned observation, no runtime change

Mandate: separate identity lease waiting/holding and CPU from perf134 evidence, using the existing official synthetic factory only. No source runtime/auth/session/configuration/timeouts/workflow/gate changes.

## Source and route
- Base diagnostic branch diag/perf-scale124 head215cd564dccacfa54dcfb361b223c432aa09e384; no active run.
- Synchronize the two differing runtime blobs to released Beta127 de47b740961d0a3d24329bf6a5f2ce073f7ec408 using existing Git objects: Book87123357a393be619aacd55132eb1ad7ace7b63b (removes126 query experiment) and purchasing nav059bbb5ef9081c5c11ec550571831afb48a2a7d9. All runtime blobs must then equal Beta127. No auth/session/web.py file read/edit or newly proposed admission/scalar code.
- Existing .github/workflows/scale124.yml blob06556722baa48c3c70fdff8041fc3c31f93599ba, host blob28f9af17c9dc4735cae08e967b5e1c28739ffe24, Docker image/PG18.7/schema76/fixture authority remain unchanged. One existing push-triggered job; no workflow edit, PR/full CI, hosted data, network endpoint or new service.
- Existing canonical83110-journal seed and two fixture principals;2CPU seed then.5CPU/500MB shared app+PG+client read limit unchanged. No new access/grants/clock/timeout changes.

## Observation
A QA-only CPython sys/threading profiler observes calls/returns of the unchanged pinned lease generator and its direct stdlib Condition enter/wait/exit calls. It does not replace any runtime/auth/session/Condition function or change decisions. It is installed before fixture HTTP workers start and refuses an existing profiler/threads it cannot cover.
Under the existing Condition lock, numeric ACTIVE before/after snapshots identify reservation(+1) and release(-1); wait() duration is recorded separately, including condition reacquisition/scheduling. Generator yield/resume marks ready-connection use. Current execute observer records query start/end/hash within the matching lease; no SQL values, credentials, tokens, user IDs or connection objects are logged. Current query guards are not altered.
Profiler overhead is included. This is not an improvement comparison or capacity acceptance. No extrapolation to real users/production or precise unobserved server CPU.

## One bounded run
A tiny fake-generator profiler self-check before fixture seed validates wait/reservation/ready/use/release arithmetic and restoration. No new application test suite.
Warm the existing four routes for both existing principals, then ONE50-request mixed observation matching the former failing workload. No25ABBA rerun,100-user ramp, candidate126, browser suite or already-passed parity suite. Completeness/faults remain honestly counted; diagnostic success does not mark capacity failures passed.
Emit per-lease timestamps/counts, actual content result, measured CPU/cgroup samples and existing connection/SQL/fault counters. No product release or merge from this run. Reuse old exact integrity/projection/pager evidence.

## Fail closed / cleanup
If observer points are unavailable or native review denies this QA-only scope, do not run, move instruments into runtime, or use another path. Keep previous denials.
Existing host cleanup finally and always steps remove only run-labelled fixture/container/volume/image; verify steps and cleanup receipt after completion, even on failure. No runtime/Beta migration or deployment.
