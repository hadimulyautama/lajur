use laravel::routing::Router;
pub fn register(r:&mut Router){r.get("/v1/accounting/reports/snapshot",super::super::controllers::canonical_reports::snapshot);}
