//! Deliberately not added to bootstrap routing before the final combined registry/ingress gate.
use laravel::routing::Router;
pub fn register(r:&mut Router){
 r.get("/v1/accounting/period-control/periods",super::super::controllers::period_control::list);
 r.get("/v1/accounting/period-control/periods/{id}",super::super::controllers::period_control::state);
 r.get("/v1/accounting/period-control/periods/{id}/preview",super::super::controllers::period_control::preview);
 r.get("/v1/accounting/period-control/periods/{id}/history",super::super::controllers::period_control::history);
 r.post("/v1/accounting/period-control/commands",super::super::controllers::period_control::apply);
}
