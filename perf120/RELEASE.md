# Lajur120 — released catalogue validation reuse
Status RELEASED. PR https://github.com/hadimulyautama/lajur/pull/120
Head b81156baab74d7fac06f8538425679e0ab58695c; merge/runtime8b58e8ec09ecfc8017968732e38a42d999f64e39; treec7dec3ae68f826f6a290d064c29f879fecb27194.
Railway deployment920835b5-29d8-4efd-b68d-2a33c471c142 SUCCESS and Online, one replica, zero pending. Health200. Four workers scanned two eligible principals without timeout/error; selected/committed0. This proves scans, not due-posting completeness. Cold startup metadata2.13–2.15s, not claimed improved.
Schema0076, DBdeployment298feac5-9b95-44aa-b6f1-5d906c089365 and volume unchanged. Web-only source SHA patch4b2845a5-2a7e-4268-b59b-9a1c92e754c6. No DDL/migration/grant/secrets/volume/writer/financial calculation changes. Rollback1194da76f26 needs no database restore.

## Mechanism and limits
Complete initial canonical schema validation remains. Successful compiled catalogue/registry hashes only can be reused behind live snapshot+WAL markers, effective database/role/deparser context, readonly transaction and no active writer. Lookups and publication confirm the marker again. All cluster writes (even unrelated business writes), restart/config/context change, expiry60seconds or ambiguity force full validation. Bounded16process entries/128hashes each; no session/access/business result cache. Every session/company/RBAC and business rule remains live. Mutable sales previews opt out of global marker probes; their local cache and rollback/Save separation are unchanged.
This is conservative reuse during stable read workloads, not a promise to validate only once forever. Busy writes can reduce hit rate. No view/index/summary table was introduced without a query-plan benefit.
Code and details: docs/qa/perf120/CHANGE-STAMP.md.

## Matched benchmark
OwnedPG18.7 .5CPU/500MB, one sequential user, same dataset/config, ASGI/socket principal seam, ABBA10/20 observations per endpoint/variant. Cold requests included; no hosted/TLS/browser or million-row SLA claim.
Jurnal Umum median791.729→301.516ms (61.9% lower), median containerCPU392.672→152.234ms (61.2% lower). PythonCPU63.024→62.239ms. Container medianRAM329377792→329396224bytes: essentially unchanged, no RAM improvement claim.
p95813.792→873.452ms; p99/max866.243→878.223ms. Therefore tail latency is NOT proven improved. Target250ms not achieved for every operation. Cheap stamp probes change total query count31–32→34–35 even though expensive catalogue recomputation is avoided; fewer total queries is not claimed.
The unchanged readonly path reuses benchmark49786635015. Preview final opt-out changes only the mutable path; its final10HTTP samples49788286495 passed with66–67SQL. No fresh p95/paired speedup claimed for that final delta.
Both tenant bank JSON hashes remained identical. Financial facts unchanged.

## Evidence and exact reuse
- Component17 plus required selected units:261 tests/19 groups PASS run49788279463/job153388945776; not fullCI. Read-path syntax/frozen SQL/baseline binding PASS49788269534/job153388911730. sales-ui jobSUCCESS but UI stepsSKIPPED because presentation unchanged. No browser claim.
- Native initial→reuse/tenant/DML/active-writer assertions reached before owned test function-name selection error in49784300589 (overallFAILURE). Explicit cache counters1,0,0. Fixture and image cleaned.
- Native DDL cost drift rejection, exact restoration and actual async first1→next0 catalogue assembly receipt49785934107/job153380862439/source1d856a1a11d05b8e47913fddf03d9416680323fd PASS. Overall runFAILURE later due fixture source-path allowlist mismatch; not relabeledSUCCESS.
- Separate outstanding HTTP benchmark49786635015/job153383273893/source74eb61860b685c76346dac573bab53847305532f SUCCESS. It uses original allowed source paths; no runner path/security guard relaxed.
- Final opt-out delta49788286495/job153388966904/source5c1683c54de9baae4c81533ddde5580210ced474 SUCCESS. It reuses the above unchanged readonly/native boundaries. All646relevant production/native source blobs match final product exactly; merge tree also matches.
- Prior119financial/writer/nativeRust/TLS18control evidence reused only unchanged code/config/scope. No fullCI, Beta/production QA writes, new services/access or heavy production benchmark.
- All owned completed containers/volumes/images and temporary synthetic fixtures removed after evidence.
Hosted authenticated UI/asset smoke NOT VERIFIED; platform health, active SHA and worker scan logs verified. Hosted p95/sample not available. Do not substitute fixture latency for real-user latency.

## Failures corrected without weakening product gates
Autocommit fixture was given explicit BEGINRRRO; canonical function selection uses actual controlled pg_proc identity; standalone tests use their repo import path; source copy uses existing owned/allowlisted /qa119/base. None changed permissions, workflow limits or release checks.

## Next authorized independent tasks
Parent18.20WIB: desktop sidebar scroll without visible scrollbar, adjustable width240default/200–400bounded with keyboard/drag/browser persistence; preserve mobile drawer/main scroll. Separate UI-only candidate.
Parent18.30WIB: Lajur personal session30days with matching server/cookies; preserve short/shared mode if any, authentication/tenant/CSRF/cookie security/logout/revoke. Current source is FastAPI+PostgreSQL, explicit server expiry8h and cookies28800seconds. No Django setting is involved in this path. No SSO/changes toFlow apps. Separate serial release; no extension of revoked/expired old sessions.
