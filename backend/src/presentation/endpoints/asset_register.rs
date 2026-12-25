use crate::presentation::controllers::asset_register as controller;
use laravel::routing::Router;
pub fn register(route: &mut Router) {
    route.get("/v1/assets/register", controller::assets);
}
