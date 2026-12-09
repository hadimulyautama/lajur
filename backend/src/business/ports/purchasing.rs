use super::Operation;
use crate::business::models::{
    Actor,
    purchasing::{Applied, Preview, Validated},
    purchasing_reads::{ReadReply, ValidatedRead},
};

/// An operation owns one canonical transaction, including source locks,
/// allocations, journal/stock adapters and the immutable command receipt.
pub trait PurchasingRepository: Send + Sync {
    fn preview<'a>(&'a self, actor: &'a Actor, command: &'a Validated) -> Operation<'a, Preview>;
    fn apply<'a>(&'a self, actor: &'a Actor, command: &'a Validated) -> Operation<'a, Applied>;
}
pub trait PurchasingReader: Send + Sync {
    fn read<'a>(&'a self, actor: &'a Actor, query: &'a ValidatedRead) -> Operation<'a, ReadReply>;
}
