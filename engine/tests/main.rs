//! The engine's tests in one program, so that the data is loaded once and they run side by side. A file here is a module of it,
//! or a program of its own (`[[test]]` in Cargo.toml): those that load changed data or write a record, and `ways`, which
//! times a call. Needs the built sources: `../sources`, or `MUSHAF_SOURCES`.
use mushaf_engine::api::Mushaf;
use mushaf_engine::layout::{LAYOUTS, Layout};
use mushaf_engine::page::Render;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

mod joined_pages;
mod layouts;
mod madd_data;
mod madd_letters;
mod pack;
mod page;
mod page_keys;
mod patterns;
mod proof;
mod ra_lam;
mod readings;
mod refusals;
mod shown;
mod silah_tie;
mod stop_data;
mod stop_ends;
mod stop_references;
mod stops;
mod tell;
mod unit;
mod words;

static SOURCES: LazyLock<PathBuf> =
    LazyLock::new(|| std::env::var_os("MUSHAF_SOURCES").map_or("../sources".into(), PathBuf::from));
/// The engine of the repository's data. It loads on every thread: a test that reads on many asks for it before it starts them,
/// since a thread that waits for it cannot help to load it.
static M: LazyLock<Mushaf> = LazyLock::new(|| Mushaf::load(Path::new(".."), &SOURCES.join("spine/hafs.jsonl")).unwrap());
/// The same with the first page layout.
static X: LazyLock<Render> = LazyLock::new(|| {
    let l = Layout::load(Path::new(".."), &SOURCES, M.e, LAYOUTS[0]).unwrap();
    Render { m: Mushaf::new(M.e), l }
});
