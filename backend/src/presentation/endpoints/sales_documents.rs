use crate::presentation::controllers::sales_documents as controller;
use laravel::routing::Router;
pub fn register(route: &mut Router) {
    route.get("/v1/sales/documents", controller::list);
}
