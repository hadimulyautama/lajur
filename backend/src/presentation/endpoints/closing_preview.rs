use laravel::routing::Router;
pub fn register(r:&mut Router){r.get("/v1/accounting/closing-preview/snapshot",super::super::controllers::closing_preview::snapshot);}
