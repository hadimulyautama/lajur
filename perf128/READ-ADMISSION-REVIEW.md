# Read admission proposal — NOT APPLIED / official scope clarification required

## Concrete scope for review

One streamed-page data-loader function in `rebuild/app/web.py`, and one small read-admission module. Proposed budget: four active streamed GET/HEAD data-loaders per ASGI event loop. A queued request has not opened its loader DB/context scope. POST/write admission, workers, SQL, SQL timeout, schema and financial writers remain unchanged. This is the performance workstream, distinct from the nine-file UI workstream.

The existing identity scope, session checks before/after, principal verification and loader body are kept together inside the admitted synchronous callable. AnyIO propagates contextvars. Queue time remains included in content-ready measurements. No cached results/identities, stale data, optimistic success, increased SQL deadline, permission bypass or removed validation.

## Why it is being proposed, not asserted as fixed

Matched25-concurrent-read native run49845256684 had baseline3/50 vs metadata-only candidate7/50 held content (SQLSTATE57014 on Book SUMMARY/DETAIL), despite lower p95. This remains a reliability failure; metadata optimization alone is not releasable. Read scheduling is a hypothesis requiring the same controlled workload and content-completeness checks, not an established root-cause cure.

## Evidence already available

Seven local AnyIO/AST cases passed before review rejection. They cover bounded active loaders, context preservation, exception/cancellation release, role/context independence, and default write-path admission. These are not native database, accounting, browser or benchmark proof. No test injection or indirect execution of rejected integration occurred.

## Risk and acceptance

The shared streaming path affects read scheduling and queue fairness across modules. Validate real synthetic HTTP/ASGI content, fresh actor/company checks after waiting, cancellation/error behavior and no connections held while queued. Compare matched baseline/candidate content failures, p50/p95/p99/max including queue time, query/connection counts and database resources. Retain strict SQL timeout and financial/tenant invariants. No release with held content. Do not claim four total database connections: identity/header/worker connections and other endpoints are outside this proposed limit.

Rollback is application-only to compatible #124 on unchanged schema76; no database restore or operational data overwrite.

## Official rejection

Auto-review rejected the attempted tree as a broad web.py replacement plus backend code under an interpreted UI-only/no-backend instruction. The proposed implementation is absent from PR125; web.py is byte-identical to #124. No other tool, path, branch, owner or QA runner is to apply it around that denial. Ask the user for the narrow backend scope clarification, then use the same official reviewer if explicitly approved. Approval is not a waiver of native safety checks.
