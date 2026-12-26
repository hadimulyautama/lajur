use crate::presentation::controllers::cash_bank as controller;
use laravel::routing::Router;
pub fn register(route: &mut Router) {
    route.get("/v1/cash-bank/accounts", controller::accounts);
    route.get("/v1/cash-bank/movements", controller::movements);
}
