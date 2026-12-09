use crate::presentation::controllers::purchasing as controller;
use laravel::routing::Router;
pub fn register(route: &mut Router) {
    const BASE: &str = "/v1/purchasing/settlements";
    route.get(&format!("{BASE}/sources"), controller::sources);
    route.get(&format!("{BASE}/sources/{{id}}"), controller::source);
    route.get(&format!("{BASE}/choices"), controller::choices);
    route.get(&format!("{BASE}/documents"), controller::documents);
    route.get(&format!("{BASE}/documents/{{id}}"), controller::document);
    route.get(
        &format!("{BASE}/documents/{{id}}/history"),
        controller::history,
    );
    route.get(
        &format!("{BASE}/requests/{{id}}"),
        controller::request_status,
    );
    route.post(&format!("{BASE}/preview"), controller::preview);
    route.get(&format!("{BASE}/documents/{{id}}/payments"), controller::payments);
    route.post(&format!("{BASE}/commands"), controller::apply);
}
