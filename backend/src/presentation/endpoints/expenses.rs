use crate::presentation::controllers::expenses as controller;
use laravel::routing::Router;
pub fn register(route: &mut Router) {
    route.get("/v1/expenses/documents", controller::documents);
    route.get("/v1/expenses/schedules", controller::schedules);
    route.get("/v1/expenses/prepaid", controller::prepaid);
    route.get("/v1/expenses/payees", controller::payees);
}
