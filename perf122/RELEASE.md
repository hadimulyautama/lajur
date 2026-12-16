# Personal-session #122
Status: RELEASED
PR https://github.com/hadimulyautama/lajur/pull/122
Product head cd94b96c99b7ac1f1c3fe779e0c5bc5322368f50; tree9e1376804bc8515177a72725188d23b12e6fac24.
Merge/runtime dbcda8ede36e9d6091329b7be7a7d79f0c96097d; merge tree identical.
Railway web6a5b5e3f-1f3b-43b3-bac5-3a5a59329857 SUCCESS online1replica; patch68875f61-73b0-4f73-9422-dbb397bfe33c committed once, no pending work.
DB298feac5 and schema0076 unchanged; no migration, grants, credential/config change.

## Cause and behavior
Active FastAPI web.py used8hours for both server session expiry and persistent cookies. Visiting /login always showed the form, even with a valid session. Active runtime is not the dormant Django runtime.
New personal logins now have a single30day2592000second lifetime in both PostgreSQL and the two cookies. /login checks the existing session and fresh company membership, then redirects to the existing landing or company selector without changing session expiry.
Old sessions retain their old server expiry and cookie lifetime. Revoked/expired/inactive sessions are not renewed. Existing Secure,HttpOnly,SameSiteStrict,CSRF/origin,password/rate-limit and per-company checks remain.
No shared-device short mode exists on this active form; no such mode was extended or introduced. No SSO/cookies shared with another app.

## Evidence
Owned native PG18.7/ASGI diagnostic df269edb16e38391d98095421e489ef8e82d291d
https://github.com/hadimulyautama/lajur/actions/runs/49797584560
Job153421000733:16delta checks passed: exact30day DB expiry, cookie flags/lifetime, actual tenant principal, valid /login redirect without extension, new client with retained cookie, no8hour upgrade, forged company, origin/CSRF, revoked membership, inactive user, expired row, explicit relogin, logout/replay and explicit revocation.
web.py blob56e128a1c3bc1715f4daeb5b6958cf431d7ad621 identical between diagnostic/product.
The first diagnostic49797068548 failed before assertions due to its missing import path. QA-only import path fixed; product unchanged. Failure retained, not described as a pass.
Required selected checks run49797326803:52units in5groups passed; sales presentation job passed. No full CI.
Owned container/volume/image removed. Canonical accounting facts unchanged. Clock controlled only at Python session timestamp boundary, not OS/PG clock/asset guards. No Beta business writes.

## Runtime
Health HTTP200 2026-12-16T12:38:29.771UTC. Four workers phase complete, eligible2/scanned2, errors0/timed_outfalse, selected0/committed0. This proves scans, not actual scheduled posting completeness.
Authenticated hosted browser/session surviving an actual hosted redeploy not tested; synthetic replacement-client and DB persistence only. No password-change route was found on active surface, so no new automatic password-reset revocation policy is claimed.
Rollback is application-only to09d3f68 (#121), preserving explicit session rows. Reverting code does not silently expire the30day rows already issued; explicit revocation remains available under existing authority.

## Next
User requested a renewed performance audit with large synthetic data and concurrent clients. Separate diagnostic underway; no scale result claimed by this release.
