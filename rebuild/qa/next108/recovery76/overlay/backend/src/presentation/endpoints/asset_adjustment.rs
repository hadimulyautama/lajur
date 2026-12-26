//! Recovery build only: preserve canonical reads, withdraw new human commands.
//! Schema, System workers, source claims and writer fences are unchanged.
use laravel::routing::Router;
pub fn register(r:&mut Router){r.get("/v1/assets/adjustments/acquisitions/{id}",super::super::controllers::asset_adjustment::book);r.get("/v1/assets/adjustments/acquisitions/{id}/options",super::super::controllers::asset_adjustment::options);}
