use crate::business::models::{Actor, Applied, Failure, Preview, ValidatedCommand};
use std::{future::Future, pin::Pin};
pub mod purchasing;

use crate::business::models::reads::{ReadQuery, ReadReply};
pub type Operation<'a, T> = Pin<Box<dyn Future<Output = Result<T, Failure>> + Send + 'a>>;
/// One persistence operation owns the canonical transaction. No caller commits
/// physical receipt separately from owned stock, cost sources, GRNI or journals.
pub trait ReceivingRepository: Send + Sync {
    fn read<'a>(&'a self, actor: &'a Actor, query: &'a ReadQuery) -> Operation<'a, ReadReply>;
    fn preview<'a>(
        &'a self,
        actor: &'a Actor,
        command: &'a ValidatedCommand,
    ) -> Operation<'a, Preview>;
    fn apply<'a>(
        &'a self,
        actor: &'a Actor,
        command: &'a ValidatedCommand,
    ) -> Operation<'a, Applied>;
}

pub mod advances;

pub mod supplier_money;
pub mod lot_conversion;

pub mod sales_returns;

pub mod closing_preview;

pub mod period_control;

pub mod asset_adjustment;

pub mod canonical_reports;

pub mod purchase_documents;
pub mod asset_register;
pub mod cash_bank;
pub mod expenses;
pub mod sales_documents;

pub mod direct_goods_money;

pub mod purchase_policy;

pub mod asset_receipt;
