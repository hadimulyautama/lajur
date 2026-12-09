use super::Operation;
use crate::business::models::{Actor,advances::{Preview,Validated,ValidatedRead,ReadReply,Outcome},purchasing::Applied};
/// One operation owns the canonical transaction, including inverse/replacement,
/// shared65 financial events, source locks and immutable bridge receipt.
pub trait AdvancesRepository:Send+Sync {
 fn preview<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Preview>;
 fn apply<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Applied>;
 fn cancel<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Outcome>;
 fn read<'a>(&'a self,actor:&'a Actor,q:&'a ValidatedRead)->Operation<'a,ReadReply>;
}
