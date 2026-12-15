//! Held until the ONE combined successor seal/ingress review. No host mount.
use laravel::routing::Router;
pub fn register(r:&mut Router){r.get("/v1/assets/adjustments/acquisitions/{id}",super::super::controllers::asset_adjustment::book);r.get("/v1/assets/adjustments/acquisitions/{id}/options",super::super::controllers::asset_adjustment::options);r.post("/v1/assets/adjustments/preview",super::super::controllers::asset_adjustment::preview);r.post("/v1/assets/adjustments/commands",super::super::controllers::asset_adjustment::apply);}
