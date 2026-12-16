# Final UI/required-check receipt — package still HOLD

Source checkout `bc340721ba1e8d1e3538c7f75452b4de47c2df16`, tree `011a683bc9f6bc8d92aa97f720a9a93ebef9a06b`. All product runtime files remain identical to the earlier integrated UI+scalar component; subsequent changes are fixture/QA only.

[Targeted run49861362212](https://github.com/hadimulyautama/lajur/actions/runs/49861362212) completed SUCCESS:
- selected required units:58 test files,692 cases; no full CI.
- sales-ui:96 actual-renderer navigation cases +42 compiled React/asset-stage delta cases, desktop1366/mobile360/390, light/dark.
- evidence artifact17028578650,14,216,270bytes, three-day retention.
[Scoped recovery run49861362258](https://github.com/hadimulyautama/lajur/actions/runs/49861362258) completed SUCCESS for both receiving/purchasing recovery and business-boundary jobs.

The compiled proof's `build.source_commit` currently records GITHUB_SHA, which is the PR event merge SHA (`95b2b6b20d5630daf1a339645a9cb52047b09e44`), **not** checkout HEAD. The official checkout step explicitly checks out PR head `bc340721ba1e8d1e3538c7f75452b4de47c2df16`; its git log confirms that head. Do not use the event SHA as source identity. Frontend hashes match the same built runtime source. A diagnostics-only metadata correction is prepared for the next necessary QA change: record git rev-parse HEAD separately from workflow_event_sha. No identical visual suite rerun is needed solely for metadata labeling.

Legacy fixture corrections are limited to exact current identity row shape and explicit absence of financial74 in a schema67-only test. No runtime guards or assertions have been waived.

Readback Railway: Beta remains #124 `43119d33678985820b2dbaa59d133231d139ffae`, deployment `eb52f532-d57a-4433-b39e-8b64935967d6` SUCCESS; stagedChanges null, pendingWork empty. No #125 rollout attempted.

**HOLD remains**: the25-read content-completeness performance gate failed (baseline3/50 vs candidate7/50 held). Proposed backend read admission is absent after official auto-review rejection. No retry by another path or indirect QA execution. Narrow backend scope clarification is needed; once approved, native matched reliability/latency testing remains mandatory before one combined release. UI success is not a latency/reliability fix.
