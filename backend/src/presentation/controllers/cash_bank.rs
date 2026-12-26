//! HTTP mapping for the cash and bank lists; the company comes from the signed context.
use super::{
    filters::Fields,
    receiving::{error_response, success},
};
use crate::{
    bootstrap::Services,
    business::models::{Failure, Id, cash_bank::CashQuery},
    presentation::middleware::internal::VerifiedContext,
};
use laravel::prelude::*;
use std::sync::Arc;

fn cash_query(raw: &str, company: Id) -> Result<CashQuery, Failure> {
    let fields = Fields::parse(raw, &[])?;
    Ok(CashQuery {
        company,
        q: fields.text("q", "").to_owned(),
        page: fields.number("page", 1)?,
        per_page: fields.number("per_page", 20)?,
    })
}
pub async fn accounts(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let raw = request.uri().query().unwrap_or("");
    let query = match cash_query(raw, context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_cash_bank(context);
    match case.accounts(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}
pub async fn movements(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let raw = request.uri().query().unwrap_or("");
    let query = match cash_query(raw, context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_cash_bank(context);
    match case.movements(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}
