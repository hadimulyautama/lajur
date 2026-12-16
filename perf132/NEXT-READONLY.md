# Next performance checkpoint — read-only, NOT IMPLEMENTED

Current live127 de47b740961d0a3d24329bf6a5f2ce073f7ec408. Held126 evidence remains [RESULT.md](RESULT.md). All completed synthetic fixtures cleaned; no new heavy job pending.

The50-request ramp recorded10 identity lease TimeoutErrors (fresh-session/principal) and1 journal-number resolver SQL timeout. Pool source identity_pool118.py blob5c865ccfc65f4c412a97d79092009f6e83ca2ee8 has2slots/3s wait and a SELECT1 ping on every reused connection. finally releases the active slot; no leak has been proven. identity_stream116.py allowlists only two fresh SESSION/PRINCIPAL SELECTs and appends LOGIN/expiry checks. Human/session verdicts are not cached.

A narrowly scoped next read-only investigation can split lease queue time, connection hold time, ping and guard SQL time in the same authorized fixture/trace, with bounded repetitions only for missing evidence. The duplicate roundtrip is a hypothesis, not the demonstrated root. Do not remove fresh identity/role/LOGIN/expiry checks, alter limits/deadlines, cache verdicts, or retry denied read-admission/web/scalar paths. No pool/identity code was changed, no alternate owner/runner used and no new job started for this hypothesis.

The shared structural registry fingerprint1a6fdbb5 remains the largest recorded slow-SQL bucket; thresholded SQL timings overlap across requests and are not wall-time totals. Summary EXPLAIN does not show materialization amplification or temp spill, so a new view/index is not yet justified. Two-principal combined0.5CPU/500MB fixture is not production capacity, and no production load test is authorized.
