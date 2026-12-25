use super::Operation;
use crate::business::models::{Actor,Id,asset_receipt::{Context,Validated,Preview,Applied,Choices}};
pub trait AssetReceiptRepository:Send+Sync{
 fn choices<'a>(&'a self,a:&'a Actor,id:&'a Id,kind:&'a str,q:&'a str,page:u32)->Operation<'a,Choices>;
 fn context<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Context>;
 fn preview<'a>(&'a self,a:&'a Actor,c:&'a Validated)->Operation<'a,Preview>;
 fn apply<'a>(&'a self,a:&'a Actor,c:&'a Validated)->Operation<'a,Applied>;
}
