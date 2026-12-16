# #125 extraction to UI-only, 17 December 2026

Latest release coordination requires preserving the nine audited UI presentation files while excluding the failed scalar-fingerprint optimization from #125. The original product candidate `bc340721ba1e8d1e3538c7f75452b4de47c2df16` and diagnostic run49845256684 remain in history. The failed3/50→7/50 content-completeness result is **not** relabeled as passing.

The scalar component source and seven test definitions are retained here for private evidence, in addition to existing immutable Git commits/native diagnostic branches. They are excluded together from the UI release by one forward commit. No history rewrite or deployment occurs during extraction. UI source stays byte-identical to the already-tested nine-file handoff.

Restore `rebuild/app/catalogue_reads118.py` to exact Beta #124 blob `b7af816cbe805bbaa198f0392008306a4213e5f6`. No web.py/admission, SQL, financial writer, permission, schema, workflow or data changes. Do not reapply or indirectly execute the rejected read-admission proposal.

Performance at25 concurrent reads remains unresolved; this UI-only release must not be presented as that fix. Official required checks and source/rollback binding apply to the exact extracted candidate. Reuse138 browser checks/compiled source proof when unchanged; mandatory automation may still execute selected checks.
