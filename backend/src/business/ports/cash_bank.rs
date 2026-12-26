use super::Operation;
use crate::business::models::{
    Actor,
    cash_bank::{CashAccount, CashMovement, CashQuery},
    reads::Snapshot,
};
pub trait CashBankRepository: Send + Sync {
    fn accounts<'a>(&'a self, actor: &'a Actor, query: &'a CashQuery) -> Operation<'a, Snapshot<CashAccount>>;
    fn movements<'a>(&'a self, actor: &'a Actor, query: &'a CashQuery) -> Operation<'a, Snapshot<CashMovement>>;
}
