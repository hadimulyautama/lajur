# Startup75 adapter — private implementation contract

Based on native ownership proof run48993505033/head8e788a2. Do not rerun its15identical cases. SQL installer remains SHA25604fafe45b12b86edf57c9c4f08219d1daa4aa21e3b587b3e126eb93428a68141.

Build a sealed image resource from existing exact installer/closed registry predicates; do not send psql metacommands through psycopg.execute. Runtime runs only in the dedicated DB service before network listeners, as PostgreSQL OS owner via genuine socket. No admin network principal, SSH, new service, GRANT or TLS change.

Keep maintenance_core.py byte-identical. Require physical guard, maintenance lease774 followed by installer772/schema771 in the psql transaction, fresh state after lock, no other application session, no prepared transaction/readonly override and no unresolved durable owner. The only runtime principal is existing localpostgres; role/domain/data-dir guards are not relaxed.

Persist operation intent and typed owner/receipt on the existing DB volume before SQL. Foreign owner alwaysHOLD. On uncertain commit, reconcile exact target via full closed registry/catalogue and historical data hashes before any retry; never replay blindly or reset another maintenance override. Same-target repeat is verified no-op. Keep original journal/history and code rollback compatible with75.

Fixture stage next: canonical74 with two tenants, package exact SQL and before/after predicates; exercise actual driver initial transition, verified repeat, contention/fault rollback/ownership and compatible reader gate, then cleanup. Native ownership15 and driver11 proofs are saved and reused; the actual opt-in pg-start wrapper is the next qualification delta. Wiring exists only on the private candidate; Beta flags/settings remain unchanged.
