use crate::business::models::{Actor,Id,asset_adjustment::*};
use super::Operation;
pub trait AssetRepository:Send+Sync{
 fn book<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Book>;
 fn options<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Options>;
 fn history<'a>(&'a self,a:&'a Actor,id:&'a Id,page:u32,per_page:u32)->Operation<'a,History>;
 fn preview<'a>(&'a self,a:&'a Actor,p:&'a PreviewRequest)->Operation<'a,Preview>;
 fn apply<'a>(&'a self,a:&'a Actor,p:&'a Validated)->Operation<'a,Applied>;
}
