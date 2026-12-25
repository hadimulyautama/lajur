//! Business port only; source authority/nonce/ledger remain in canonical SQL.
use crate::business::{models::{Actor,purchasing::Applied,advances::Outcome,direct_goods_money::{Validated,Preview,ValidatedRead,ReadReply}},ports::Operation};
pub trait DirectGoodsMoneyRepository:Send+Sync {
    fn preview<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Preview>;
    fn apply<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Applied>;
    fn cancel<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Outcome>;
    fn read<'a>(&'a self,actor:&'a Actor,q:&'a ValidatedRead)->Operation<'a,ReadReply>;
}
