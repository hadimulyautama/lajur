# PERF137 — concrete registry-query proposal, not executed

Status: VERIFIED source/trace mapping; PROPOSED text diff only; no product file or test runner changed, no benchmark/fixture/deployment.

## What can be addressed
Exact Beta127 source de47b740961d0a3d24329bf6a5f2ce073f7ec408:
- next110_startup.py blob90178ef39bd6bcc0af1f19edad8a3dc62322f425 pins next110_registry.sql to1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3.
- That exact registry query appears once in the captured slow statements of EVERY one of80 measured requests in perf136. It validates live metadata for120 controlled objects and calls the existing financial registry. It is not a business balance query.
- catalogue_reads118._query rebuilt from pinned projection source maps exactly to51582d2b3839cb5648207c88cde481782160a0d69f1f995673479cd5e85b15df. It is the full catalogue projection seen7times in the candidate trace (7.436s overlapping captured execute wall-time,max2.380s). Baseline has no captured>100ms sample of this query; that does not prove no execution.
- Candidate had38miss_eligible events and38more execute calls. Current stamps include WAL,transaction snapshot,role,endpoint and formatting. Logs do not record which stamp field changed. No claim that the new journal SQL caused misses or that missing cache reuse is a bug; invalidation may be required.
- No CPU attribution can be obtained by adding these overlapping wall-time samples. Existing perf136 decision remainsHOLD, not a release.

## Different from the failed scalar-cache experiment
perf128/ROOT-CAUSE.md documents the earlier source76 scalar-result caching behind epoch120, whose25-read reliability later worsened. That implementation is NOT revived, copied or routed elsewhere.
This proposal changes only the read SQL's work shape; every registry evaluation still runs, with current cache/guard behavior unchanged.

## Concrete proposed diff
Files:
1. rebuild/app/next110_registry.sql
2. rebuild/app/next110_startup.py (only REGISTRY_SQL_SHA pin update)

Current query creates candidate function/relation metadata under namespace lajur, then selects exact120 object identities. Proposed early predicates restrict pg_proc.proname to84 required function basenames and pg_class.relname to36 required relation names before formatting/JSON construction. The final exact signature/name filter remains verbatim, so overloads are still included/excluded by the same exact identities. All selected owner,ACL,RLS,column,index,trigger,policy,source/default/type fields and nested registry remain unchanged.
Canonical output REGISTRY_SHA stays7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a.
Proposed SQL SHA256:82442ff9cf44c5c7bfa272754d6c4e66b9842f1ce9324e4bc14dbafa824c92e5.
Text-only patch is adjacent in registry-pushdown-proposal.patch.txt. It has NOT been applied to a product or diagnostic executable tree.
Planner may already defer some work, so gain is a hypothesis, not VERIFIED performance. Existing system-catalogue indexes may help; no new index/view/DDL or materialized result is proposed.

## Formal execution boundary found
The existing metadata job perf111-catalogue.yml uses rebuild/qa/perf111/profile.py at Beta127. Its current code-only scope lock is:
    assert changed<=allowed and {'rebuild/app/metadata_catalogue.py','rebuild/qa/perf111/profile.py'}<=changed
The allowed set does NOT include either new registry file. Its BASE is released110 and its checks describe the old111 experiment. This is not an available execution route for this new two-file proposal without a properly reviewed successor scope.
Do not amend/bypass that assertion ad hoc, change workflow/required checks, route into a less restrictive runner, or copy the operation to another owner/tool. No such execution or gate alteration was attempted.
No standalone non-executing native permission-review API is present in the current tools; GitHub PR reviews/app-permission settings are not substitutes. This document is ready for scope review; no review submission or approval is falsely claimed.

## Minimum review and future proof
A formal scope review would need the two-file query/pin diff and an exact metadata-only fixture/harness contract based on127, preserving authentication,TLS/socket ownership,locks,timeouts,role checks,canonical validators,serialization and cleanup. It must explicitly authorize the new experiment's file scope instead of pretending it fits the old111 allowlist.
After that, component tests should prove old/new registry output equality under existing tenant/System contexts, reject controlled function/relation drift equivalently on owned disposable schema76 transactions, and retain unrelated-object/overload scope semantics. No GRANT or access broadening. Capture EXPLAIN and paired CPU/elapsed measurements. Metadata-only component proof is not a replacement for the later exact application workload/release gates.
Reuse already valid perf135/136 integrity/UI/carry results for unchanged artifacts; no need to repeat them now. Do not claim a250ms target or completion until measured. Beta remains untouched in this work; no temporary fixtures were created.
