use super::Operation;
use crate::business::models::{
    Actor,
    asset_register::{AssetFacts, RegisterQuery},
    reads::Snapshot,
};
pub trait AssetRegisterRepository: Send + Sync {
    fn assets<'a>(&'a self, actor: &'a Actor, query: &'a RegisterQuery) -> Operation<'a, Snapshot<AssetFacts>>;
}
