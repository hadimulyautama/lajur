use crate::presentation::controllers::receiving as controller;
use laravel::routing::Router;
pub fn register(route: &mut Router) {
    const BASE: &str = "/v1/purchasing/receiving";
    route.get(&format!("{BASE}/orders"), controller::orders);
    route.get(&format!("{BASE}/orders/{{id}}"), controller::order);
    route.get(&format!("{BASE}/choices"), controller::choices);
    route.get(&format!("{BASE}/receipts"), controller::receipts);
    route.get(&format!("{BASE}/receipts/{{id}}"), controller::receipt);
    route.get(
        &format!("{BASE}/receipts/{{id}}/history"),
        controller::history,
    );
    route.get(
        &format!("{BASE}/requests/{{id}}"),
        controller::request_status,
    );
    route.post(&format!("{BASE}/preview"), controller::preview);
    route.post(&format!("{BASE}/commands"), controller::apply);
}
