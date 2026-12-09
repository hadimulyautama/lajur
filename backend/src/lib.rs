//! Lajur API. Business contracts have no HTTP, ORM or PostgreSQL dependencies.
pub mod business;
#[cfg(feature = "channel")]
pub mod presentation;

#[cfg(feature = "runtime")]
pub mod config;
#[cfg(feature = "runtime")]
pub mod persistence;

#[cfg(feature = "runtime")]
pub mod bootstrap;
