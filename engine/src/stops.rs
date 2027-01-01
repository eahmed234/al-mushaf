//! The stop data: how every word of a page is drawn when the reader stops on it, for a client with no engine (the word
//! card's "Stop here"; docs/packs.md, "Stop data", has the format). It is beside the packs, in files of its own.
//!
//! `unread` says which rules a stop drops, `reads` reads the stops, `plan` draws a page's, `format` is the file, and `checks`
//! holds it to the engine.
//!
//! No rule is here: every form, name, page and key is the engine's, and every word's item the page view's.
//!
//! A stop on a word X is two passages. One runs from two words before X (from the sūrah's first where that is nearer)
//! to X and stops there: X's stop form, and the word before it, read joined as the page reads it; where X has more than
//! one form, each is read. The other runs from the word after X to the second after that (or the sūrah's last): a fresh
//! start, and the word after it, joined. The page is drawn with those words in place of its own, Ḥafṣ's stop on X
//! beside them, and the words whose items are then not the page's own are what the stop changes. A stop changes nothing
//! else of a page: `checks::Whole` reads whole āyāt and compares.
//!
//! A reader may stop at every āyah's end, or at every sign that allows it (web/src/stops.ts `composed`): the stops of a page
//! are then drawn together, each word by the one stop that redraws it. Two things no stop of the page says alone: how the
//! page's first word starts after a stop on the word before the page (`PageStops::before`), and the words that two stops
//! near each other both redraw (`PageStops::near`), as in an āyah of two words.
//!
//! The forms are read with every option at its default. A client whose choice gives another value to an option a stop
//! lists does not draw the stop: it says so.
use crate::pack::At;
use crate::page::WordItem;
use crate::vocab::Key;

pub mod checks;
mod format;
mod plan;
mod reads;
mod unread;

pub use format::{
    Again, Bundle, By, Delta, Drawn, Form, Near, PageRow, PageStops, RuleNames, Stop, StopKey, StopRow, WayLabels, base_hash, bundles,
    view_hash,
};
pub use plan::{page_stops, signed};
pub use reads::{End, Lengths, Reads, Said, Way, WaysRow};
pub(crate) use unread::hamzah_rules;
pub use unread::{Unread, changed_hamzahs, writing_only};

pub const SCHEMA: u32 = 1;
/// The words read before the stop, and after the fresh start.
const BEFORE: usize = 2;
const AFTER: usize = 2;
/// The stops drawn on one view are so many words apart: the words of two of them never meet.
const STRIDE: usize = 7;
/// Two stops more words apart than this redraw no word both: the first redraws up to the second word after it, the other
/// from the word before it.
const NEAR: usize = AFTER + 1;
/// The table of the ways to start on a word.
const START: &str = "start";
/// The option a stop only names, in the rule of the stopped word: the length of the madd before its last letter. A client
/// draws the stop whatever its value is, with that value written in ([`said`]; `web/src/stops.ts` has the same).
pub const SAID: &str = Key::MaddArid.name();
/// The item with another value of [`SAID`] than the default, which is Ḥafṣ's for every rāwī: the rule named by it, now
/// another than his, with its bar in the order of the rules.
fn said(it: &mut WordItem<At>, value: &str) {
    let Some(j) = it.rules.iter().position(|r| r.cat == SAID && r.slot.is_none()) else { return };
    it.rules[j].wajh = value.to_owned().into();
    it.rules[j].differs = true;
    let bar = At(it.slot, j as u32);
    let i = it.bars.iter().position(|b| *b == bar || (b.0 == it.slot && b.1 > bar.1)).unwrap_or(it.bars.len());
    if it.bars.get(i) != Some(&bar) {
        it.bars.insert(i, bar);
    }
}
