//! HTTP mapping for the expense lists; the company comes from the signed context.
use super::{
    filters::Fields,
    receiving::{error_response, success},
};
use crate::{
    bootstrap::Services,
    business::models::{
        Failure, Id,
        expenses::{
            ExpenseKind, ExpenseOrder, ExpenseQuery, ExpenseStatus, PrepaidQuery, ScheduleQuery,
            ScheduleStatus,
        },
    },
    presentation::middleware::internal::VerifiedContext,
};
use laravel::prelude::*;
use std::sync::Arc;

fn optional(fields: &Fields, name: &str) -> Option<String> {
    Some(fields.text(name, "").to_owned()).filter(|value| !value.is_empty())
}
fn contact(fields: &Fields, name: &str) -> Result<Option<Id>, Failure> {
    optional(fields, name)
        .map(|value| Id::parse(&value, name))
        .transpose()
}
fn expense_query(raw: &str, company: Id) -> Result<ExpenseQuery, Failure> {
    let fields = Fields::parse(raw, &["status", "kind", "order", "from", "to", "payee"])?;
    Ok(ExpenseQuery {
        company,
        q: fields.text("q", "").to_owned(),
        status: ExpenseStatus::parse(fields.text("status", "semua"))?,
        kind: ExpenseKind::parse(fields.text("kind", "semua"))?,
        order: ExpenseOrder::parse(fields.text("order", "tanggal_desc"))?,
        from: optional(&fields, "from"),
        to: optional(&fields, "to"),
        payee: contact(&fields, "payee")?,
        page: fields.number("page", 1)?,
        per_page: fields.number("per_page", 20)?,
    })
}
fn schedule_query(raw: &str, company: Id) -> Result<ScheduleQuery, Failure> {
    let fields = Fields::parse(raw, &["status"])?;
    Ok(ScheduleQuery {
        company,
        q: fields.text("q", "").to_owned(),
        status: ScheduleStatus::parse(fields.text("status", "semua"))?,
        page: fields.number("page", 1)?,
        per_page: fields.number("per_page", 20)?,
    })
}
fn prepaid_query(raw: &str, company: Id) -> Result<PrepaidQuery, Failure> {
    let fields = Fields::parse(raw, &[])?;
    Ok(PrepaidQuery {
        company,
        q: fields.text("q", "").to_owned(),
        page: fields.number("page", 1)?,
        per_page: fields.number("per_page", 20)?,
    })
}
fn payee_query(raw: &str, company: Id) -> Result<(Id, Option<Id>), Failure> {
    let fields = Fields::parse(raw, &["selected"])?;
    Ok((company, contact(&fields, "selected")?))
}
pub async fn documents(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let raw = request.uri().query().unwrap_or("");
    let query = match expense_query(raw, context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_expenses(context);
    match case.documents(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}
pub async fn schedules(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let raw = request.uri().query().unwrap_or("");
    let query = match schedule_query(raw, context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_expenses(context);
    match case.schedules(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}
pub async fn prepaid(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let raw = request.uri().query().unwrap_or("");
    let query = match prepaid_query(raw, context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_expenses(context);
    match case.prepaid(&actor, query).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}
pub async fn payees(services: Inject<Services>, request: Request) -> Response {
    let context = match request.extension::<Arc<VerifiedContext>>().cloned() {
        Some(value) => value,
        None => return error_response(Failure::forbidden(), None),
    };
    let raw = request.uri().query().unwrap_or("");
    let query = match payee_query(raw, context.company().clone()) {
        Ok(value) => value,
        Err(error) => return error_response(error, None),
    };
    let (actor, case) = services.scope_expenses(context);
    match case.payees(&actor, &query.0, query.1).await {
        Ok(page) => success(page, 200),
        Err(error) => error_response(error, None),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn id() -> Id {
        Id::parse("00000002-1111-4111-8111-111111111111", "id").unwrap()
    }
    #[test]
    fn expense_filters_are_closed() {
        for raw in ["status=aktif", "kind=lain", "order=total", "payee=x", "company=x", "q=a&q=b", "page=x"] {
            assert!(expense_query(raw, id()).is_err(), "{raw}");
        }
        let query = expense_query("status=belum&from=2026-01-01&payee=", id()).unwrap();
        assert_eq!((query.status.as_str(), query.from.as_deref()), ("belum", Some("2026-01-01")));
        assert!(query.payee.is_none() && query.to.is_none());
        assert!(schedule_query("status=lunas", id()).is_err());
        assert!(schedule_query("status=tertahan", id()).is_ok());
        assert!(prepaid_query("status=aktif", id()).is_err());
    }
}
