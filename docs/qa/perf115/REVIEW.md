# PERF115-CAT02 — reuse canonical metadata element serialization
Review status: implementation pending native gate.
Base Beta1141c9cb6dcc20d69752cc5424d6e580f48b7825a48, schema0076.

The remaining repeated work is constructing large JSONB aggregates and serializing the same public catalogue elements separately for31 scopes. Keep the original per-object JSONB builders and all31 original hashes. Materialize each element's PostgreSQL-generated canonical text once, aggregate text in the exact original order, then hash the canonical object text. No persistent schema/ready/role/tenant verdict cache. Every request still gets fresh RR/read-only metadata and original role/registry/source validation.

A small native JSONB layout calibration is checked within each SQL execution; an unrecognized layout uses the original JSONB builder. No hand encoding of element strings/numbers: PostgreSQL serializes each original JSONB element. Empty aggregates stay JSON null. Direct original SHAPE/hash oracle on both staff tenants/identity, forced layout-fallback, empty32nd scope, Unicode/quote/backslash column metadata, trigger/FK drift and current76 marker drift must pass. App/source helper AST is unchanged except QUERY and new calibration constant.

One synthetic PG18.7,.5CPU/500MB job; paired114 vs candidate ABBA on actual Journal General and Asset Purchase streamed entry points,2tenants,60manual journals each,page20+lookahead,20samples/route/variant. Asset list empty, not a scale test. Reuse114 unchanged manual/direct-invoice route implementation proofs,113 unchanged worker/lifetime, and exact frontend/Rust/financial contracts; no full CI or cosmetic reruns. No new schema/index/permissions/timeout/resources or business-rule changes.

Hold until measured benefit, independent hash/data/tenant parity, connection/facts and owned fixture cleanup pass. Web-only release, compatible schema76 rollback to exact114 image a1ab0787-76d5-4257-9ec3-9decd7789472. Postrelease must observe later worker polls; no authenticated visual/TLS or large-scale claim.
