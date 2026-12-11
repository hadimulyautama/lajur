//! Structural document actions shared by adapters with the same lifecycle.
//! Cancellation/status actions with different semantics retain their own types.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum DocumentAction {
    Create,
    Update,
    Delete,
}
