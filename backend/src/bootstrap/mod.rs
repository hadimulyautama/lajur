//! The only module that assembles concrete persistence with use cases.
use crate::{
    business::{models::Actor, services::input::Day, use_cases::receiving::Receiving},
    config::Database,
    persistence::{
        dao::receiving::{Dao, DbIdentity, StartGuard},
        repositories::receiving::Repository,
    },
    presentation::{
        endpoints,
        middleware::{
            gate::Gate,
            internal::{VerifiedContext, Verifier},
        },
    },
};
use laravel::{foundation::ApplicationBuilder, prelude::*};
use std::sync::Arc;
pub struct Services {
    dao: Arc<Dao>,
    verifier: Arc<Verifier>,
}
impl Services {
    pub fn new(database: Arc<Database>, verifier: Arc<Verifier>) -> Self {
        Self {
            dao: Arc::new(Dao::new(database)),
            verifier,
        }
    }
    pub fn scope(&self, context: Arc<VerifiedContext>) -> (Actor, Receiving<Repository>, Day) {
        let (actor, identity, guard) = self.context_parts(context);
        let repository = Repository::new(Arc::clone(&self.dao), identity, guard);
        let today = business_day_at(time::OffsetDateTime::now_utc());
        (actor, Receiving::new(repository), today)
    }
    pub fn scope_asset_receipt(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::asset_receipt::AssetReceipt<crate::persistence::repositories::asset_receipt::Repository>,Day){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::asset_receipt::AssetReceipt(crate::persistence::repositories::asset_receipt::Repository::new(Arc::clone(&self.dao),identity,guard)),business_day_at(time::OffsetDateTime::now_utc()))
    }
    pub fn scope_purchasing(
        &self,
        context: Arc<VerifiedContext>,
    ) -> (
        Actor,
        crate::business::use_cases::purchasing::Purchasing<
            crate::persistence::repositories::purchasing::Repository,
        >,
        Day,
    ) {
        let (actor, identity, guard) = self.context_parts(context);
        let repository = crate::persistence::repositories::purchasing::Repository::new(
            Arc::clone(&self.dao),
            identity,
            guard,
        );
        (
            actor,
            crate::business::use_cases::purchasing::Purchasing::new(repository),
            business_day_at(time::OffsetDateTime::now_utc()),
        )
    }
    pub fn scope_advances(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::advances::Advances<crate::persistence::repositories::advances::Repository>,Day){
        let(actor,identity,guard)=self.context_parts(context);
        let repository=crate::persistence::repositories::advances::Repository::new(Arc::clone(&self.dao),identity,guard);
        (actor,crate::business::use_cases::advances::Advances::new(repository),business_day_at(time::OffsetDateTime::now_utc()))
    }
    pub fn scope_supplier_money(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::supplier_money::SupplierMoney<crate::persistence::repositories::supplier_money::Repository>,Day) {
        let(actor,identity,guard)=self.context_parts(context);
        let repository=crate::persistence::repositories::supplier_money::Repository::new(Arc::clone(&self.dao),identity,guard);
        (actor,crate::business::use_cases::supplier_money::SupplierMoney::new(repository),business_day_at(time::OffsetDateTime::now_utc()))
    }
    pub fn scope_lot_conversion(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::lot_conversion::LotConversion<crate::persistence::repositories::lot_conversion::Repository>,Day) {
        let(actor,identity,guard)=self.context_parts(context);
        let repository=crate::persistence::repositories::lot_conversion::Repository::new(Arc::clone(&self.dao),identity,guard);
        (actor,crate::business::use_cases::lot_conversion::LotConversion::new(repository),business_day_at(time::OffsetDateTime::now_utc()))
    }
    pub fn scope_sales_returns(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::sales_returns::SalesReturns<crate::persistence::repositories::sales_returns::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        let repository=crate::persistence::repositories::sales_returns::Repository::new(Arc::clone(&self.dao),identity,guard);
        (actor,crate::business::use_cases::sales_returns::SalesReturns::new(repository))
    }
    pub fn scope_closing_preview(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::closing_preview::ClosingPreview<crate::persistence::repositories::closing_preview::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::closing_preview::ClosingPreview(crate::persistence::repositories::closing_preview::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_period_control(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::period_control::PeriodControl<crate::persistence::repositories::period_control::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::period_control::PeriodControl(crate::persistence::repositories::period_control::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_asset_adjustment(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::asset_adjustment::AssetAdjustment<crate::persistence::repositories::asset_adjustment::Repository>){
        let trace=context.request_trace().clone();let(actor,identity,guard)=self.context_parts(context);let identity=identity.traced(trace);
        (actor,crate::business::use_cases::asset_adjustment::AssetAdjustment(crate::persistence::repositories::asset_adjustment::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_canonical_reports(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::canonical_reports::CanonicalReports<crate::persistence::repositories::canonical_reports::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::canonical_reports::CanonicalReports(crate::persistence::repositories::canonical_reports::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_purchase_documents(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::purchase_documents::PurchaseDocuments<crate::persistence::repositories::purchase_documents::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::purchase_documents::PurchaseDocuments(crate::persistence::repositories::purchase_documents::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_asset_register(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::asset_register::AssetRegister<crate::persistence::repositories::asset_register::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::asset_register::AssetRegister(crate::persistence::repositories::asset_register::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_cash_bank(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::cash_bank::CashBank<crate::persistence::repositories::cash_bank::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::cash_bank::CashBank(crate::persistence::repositories::cash_bank::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_expenses(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::expenses::Expenses<crate::persistence::repositories::expenses::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::expenses::Expenses(crate::persistence::repositories::expenses::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_sales_documents(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::sales_documents::SalesDocuments<crate::persistence::repositories::sales_documents::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::sales_documents::SalesDocuments(crate::persistence::repositories::sales_documents::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    pub fn scope_direct_goods_money(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::direct_goods_money::DirectGoodsMoney<crate::persistence::repositories::direct_goods_money::Repository>,Day) {
        let(actor,identity,guard)=self.context_parts(context);
        let repository=crate::persistence::repositories::direct_goods_money::Repository::new(Arc::clone(&self.dao),identity,guard);
        (actor,crate::business::use_cases::direct_goods_money::DirectGoodsMoney::new(repository),business_day_at(time::OffsetDateTime::now_utc()))
    }
    pub fn scope_purchase_policy(&self,context:Arc<VerifiedContext>)->(Actor,crate::business::use_cases::purchase_policy::PurchasePolicy<crate::persistence::repositories::purchase_policy::Repository>){
        let(actor,identity,guard)=self.context_parts(context);
        (actor,crate::business::use_cases::purchase_policy::PurchasePolicy(crate::persistence::repositories::purchase_policy::Repository::new(Arc::clone(&self.dao),identity,guard)))
    }
    fn context_parts(&self, context: Arc<VerifiedContext>) -> (Actor, DbIdentity, StartGuard) {
        let actor = Actor {
            id: context.actor().clone(),
            company: context.company().clone(),
            company_admin: true,
        };
        let identity = DbIdentity::new(
            context.actor().clone(),
            context.company().clone(),
            context.principal().to_owned(),
            context.principal_oid(),
        );
        let verifier = Arc::clone(&self.verifier);
        let guard: StartGuard = Arc::new(move || {
            verifier
                .check_start(&context)
                .map_err(|_| crate::business::models::Failure::forbidden())
        });
        (actor, identity, guard)
    }
}
// Existing inventory-cost policy is Asia/Jakarta (WIB, UTC+07:00).
// Bootstrap, pure validation and canonical SQL must agree without changing
// any process/server/database timezone configuration.
fn business_day_at(moment: time::OffsetDateTime) -> Day {
    let wib = time::UtcOffset::from_hms(7, 0, 0).expect("WIB offset is valid");
    Day::parse(&moment.to_offset(wib).date().to_string(), "today").expect("WIB date is valid")
}
pub fn configure(database: Arc<Database>, verifier: Arc<Verifier>) -> ApplicationBuilder {
    let gate = Gate::new(Arc::clone(&verifier));
    let services = Services::new(database, verifier);
    Application::configure()
        .with_services(move |app| {
            app.instance(services);
        })
        .with_middleware(move |middleware, _| {
            // Private API: no form method spoofing, input rewriting, session or
            // independent authentication. Existing ingress owns staff auth/CSRF.
            middleware
                .remove::<laravel::http::middleware::TrimStrings>()
                .remove::<laravel::http::middleware::ConvertEmptyStringsToNull>()
                .remove::<laravel::http::middleware::SpoofMethods>()
                .trust_hosts(["127.0.0.1", "localhost"])
                .prepend(gate);
        })
        .with_routing(|routes, _| {
            routes.api(endpoints::receiving::register);
            routes.api(endpoints::purchasing::register);
            routes.api(endpoints::advances::register);
            routes.api(endpoints::supplier_money::register);
            routes.api(endpoints::lot_conversion::register);
            routes.api(endpoints::sales_returns::register);
            routes.api(endpoints::closing_preview::register);
            routes.api(endpoints::period_control::register);
            routes.api(endpoints::asset_adjustment::register);
            routes.api(endpoints::canonical_reports::register);
            routes.api(endpoints::purchase_documents::register);
            routes.api(endpoints::asset_register::register);
            routes.api(endpoints::cash_bank::register);
            routes.api(endpoints::expenses::register);
            routes.api(endpoints::sales_documents::register);
            routes.health("/up");
        })
}

#[cfg(test)]
mod tests;
