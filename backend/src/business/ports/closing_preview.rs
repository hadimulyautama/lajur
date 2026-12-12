use super::Operation;
use crate::business::models::{Actor,closing_preview::{Query,Snapshot}};
pub trait ClosingRepository:Send+Sync {fn snapshot<'a>(&'a self,actor:&'a Actor,query:&'a Query,from:&'a str,to:&'a str)->Operation<'a,Snapshot>;}
