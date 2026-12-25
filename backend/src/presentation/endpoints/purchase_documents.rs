use crate::presentation::controllers::purchase_documents as controller;
use laravel::routing::Router;
pub fn register(route: &mut Router) {
    route.get("/v1/purchasing/documents", controller::documents);
    route.get("/v1/purchasing/documents/assets", controller::assets);
    route.get("/v1/purchasing/documents/payments", controller::payments);
}
