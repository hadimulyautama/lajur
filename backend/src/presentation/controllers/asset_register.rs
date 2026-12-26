//! HTTP mapping for the asset register; the company comes from the signed context.
use super::{
    filters::Fields,
    receiving::{error_response, success},
};
use crate::{
    bootstrap::Services,
    business::models::{Failure, Id, asset_register::RegisterQuery},
    presentation::middleware::internal::VerifiedContext,
};
use laravel::prelude::*;
use std::sync::Arc;

fn register_query(raw: &str, company: Id) -> Result<RegisterQuery, Failure> {
    let fields = Fields::parse(raw, &["status"])?;
    Ok(RegisterQuery {
        company,
        q: fields.text("q", "").to_owned(),
        status: RegisterQuery::status(fields.text("status", "semua"))?,
        page: fields.number("page", 1)?,
        per_page: fields.number("per_page", 20)?,
    })
}
pub async fn assets(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let raw = request.uri().query().unwrap_or("");
    let query = match register_query(raw, context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_asset_register(context);
    match case.assets(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}
