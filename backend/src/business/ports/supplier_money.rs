//! One repository operation owns the canonical transaction and exact-body receipt.
use super::Operation;
use crate::business::models::{
    Actor,
    advances::Outcome,
    purchasing::Applied,
    supplier_money::{Preview, ReadReply, Validated, ValidatedRead},
};
pub trait SupplierMoneyRepository: Send + Sync {
    fn preview<'a>(&'a self, actor: &'a Actor, command: &'a Validated) -> Operation<'a, Preview>;
    fn apply<'a>(&'a self, actor: &'a Actor, command: &'a Validated) -> Operation<'a, Applied>;
    fn cancel<'a>(&'a self, actor: &'a Actor, command: &'a Validated) -> Operation<'a, Outcome>;
    fn read<'a>(&'a self, actor: &'a Actor, query: &'a ValidatedRead) -> Operation<'a, ReadReply>;
}
