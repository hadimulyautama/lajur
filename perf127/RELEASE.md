# Released #124

- [PR124](https://github.com/hadimulyautama/lajur/pull/124), merged/live **43119d33678985820b2dbaa59d133231d139ffae**, tree38fa40f7d9688787bf6480895767a6975a5b6a15 identical to tested product02061171. No tests repeated on the unchanged merge tree.
- Railway web **eb52f532-d57a-4433-b39e-8b64935967d6 SUCCESS**, online1/1, no warnings/criticals, exact pinned source verified. One nondestructive patch12c294e6-51f3-45a8-836b-5957ec3d2cd8 changed only web sourceSHA; no DB/volume/variables/network/resource edits. App rollback08bf2e82; schema0076 unchanged.
- HTTPS GET /health200 'ok'; GET /login200 with actual password field. No credential/session/login mutation or Beta business fixture.
- All four startup workers16:10:37UTC:2eligible/scanned/healthupdates each,0selected/committed/failed/conflicts/errors/healtherrors and timed_outFalse. This proves scan/compatibility, not a due posting. Logger INFO messages are carried on stderr and Railway labels them error; actual counters are zero.
- Matched proof and limits in COMPARISON.md; cold/warm ten-read content correct, p95 -35.97%, phase CPU -23.64%. Sequential p95514.877ms; no claim of250ms. Connections3–4 and query count31–45 remain; no all-modules/production capacity claim.
- Exploratory25 still1held SUMMARY_SQL57014. This remains active follow-up; no claim that all busy-load performance is complete.50/100,1m/10m not tested.
- No authenticated hosted Book UI smoke: official browser session previously reaches sign-in, and no extra login requested. Actual fullpage/pager/panel and numeric carry were tested through the real application ASGI entry on syntheticPG; no browser/TLS claim for that test. No frontend change.
- Required targetedCI100units passed; passed unchanged evidence reused. Native and large-run owned fixtures/volumes/images removed; heavy test slot free. No fullCI or production load test.
