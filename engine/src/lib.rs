//! The engine of al-Mushaf: what each of the twenty ruwāt reads, from the data under `data/`.
//!
//! A word is a list of segments ([`seg::Seg`]): `decode` makes it from text and `write` makes text from it. Nothing here
//! names a rāwī or a place: those are in `data/statements` and `data/relations`.
/// (a page is thousands of short strings: a build takes two thirds of the time it does with the system's allocator)
#[global_allocator]
static ALLOCATOR: mimalloc::MiMalloc = mimalloc::MiMalloc;

pub mod api;
pub mod audit;
pub mod base;
pub mod build;
pub mod canonical;
pub mod catalogue;
pub mod choices;
pub mod data;
pub mod decode;
pub mod diff;
pub mod ends;
pub mod engine;
pub mod ffi;
pub mod joins;
pub mod keys;
pub mod labels;
pub mod letters;
pub mod layout;
pub mod madd_data;
pub mod madd_place;
pub mod pack;
pub mod page;
pub mod patterns;
pub mod prove;
pub mod random;
pub mod rawi;
pub mod record;
pub mod recorded;
pub mod relations;
pub mod rules;
pub mod seg;
pub mod shahid;
pub mod shown;
pub mod slot;
pub mod sound;
pub mod span;
pub mod starts;
pub mod statements;
pub mod stops;
pub mod tell;
pub mod text;
pub mod variants;
pub mod validate;
pub mod validity;
pub mod vocab;
pub mod ways;
pub mod words;
pub mod write;
