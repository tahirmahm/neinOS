//! Persistent, version-checked computation over explicitly declared dependencies.

mod graph;
mod store;

pub use graph::*;
pub use store::*;
