//! The names of the options and of their values (`data/labels.yaml`), and the pages of the stop forms.
use crate::data::{Res, yaml};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::path::Path;

/// The table the stop forms are the values of, for every rāwī who has them.
pub const WAQF: &str = "hamz_waqf";
/// The table of the ways between two sūrahs.
pub const JOIN: &str = "basmalah";

#[derive(Clone, PartialEq, Debug, Serialize, Deserialize)]
pub struct Label {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub ar: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub en: Option<String>,
}
#[derive(Clone, PartialEq, Debug, Deserialize)]
pub struct Named {
    pub id: String,
    #[serde(flatten)]
    pub label: Label,
}
/// A rule table: one line on what it governs, and its values' names.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Table {
    pub what: String,
    pub wujuh: Vec<Named>,
}

pub struct Labels(BTreeMap<String, Table>);

impl Labels {
    pub fn load(root: &Path) -> Res<Labels> {
        yaml(&root.join("data/labels.yaml")).map(Labels)
    }
    pub fn table(&self, name: &str) -> Option<&Table> {
        self.0.get(name)
    }
    /// A value's name and the table it is from: the table given, else the first other one (in name order) that names the same
    /// value. A stop form of two hamzahs (`a+b`) has the names of both.
    pub fn of(&self, wajh: &str, table: Option<&str>) -> Option<(Label, String)> {
        let one = |w: &str| {
            let own = table.and_then(|t| self.0.get_key_value(t));
            let all = own.into_iter().chain(self.0.iter().filter(|(n, _)| Some(n.as_str()) != table));
            all.into_iter().find_map(|(n, t)| {
                let is = |x: &&Named| x.id == w && (x.label.ar.is_some() || x.label.en.is_some());
                Some((t.wujuh.iter().find(is)?.label.clone(), n.clone()))
            })
        };
        if !wajh.contains('+') {
            return one(wajh);
        }
        let parts: Vec<(Label, String)> = wajh.split('+').map(one).collect::<Option<_>>()?;
        let join = |f: fn(&Label) -> &Option<String>| {
            Some(parts.iter().map(|p| f(&p.0).clone().unwrap_or_default()).collect::<Vec<_>>().join(" + "))
        };
        let mut from: Vec<&str> = vec![];
        parts.iter().for_each(|p| if !from.contains(&p.1.as_str()) { from.push(&p.1) });
        Some((Label { ar: join(|l| &l.ar), en: join(|l| &l.en) }, from.join(", ")))
    }
    /// The names of these values, by value, of those that have one.
    pub fn names<'a>(&self, wujuh: impl IntoIterator<Item = &'a str>, table: Option<&str>) -> IndexMap<String, Label> {
        wujuh.into_iter().filter_map(|w| Some((w.to_owned(), self.of(w, table)?.0))).collect()
    }
}

/// The table of a category that is read at a table's listed words alone, whose rules name none.
pub fn listed_only(category: &str) -> Option<&'static str> {
    Some(match category {
        "ya_zaida_listed" => "ya_zaida",
        "imala_listed" => "imala",
        "naql_listed" => "naql",
        _ => return None,
    })
}

/// The pages a stop form rests on, by its label, a form of two hamzahs on both forms'. None for a label not here.
pub fn waqf_pages(label: &str) -> Vec<&'static str> {
    const RASM: [&str; 3] = ["budur 91-92", "budur 209", "wafi 119-120"];
    let mut out = vec![];
    for part in label.split('+') {
        let pages: &[&str] = match part {
            // (made mid by a prefix)
            "tahqiq" => &["wafi 122-123"],
            // (after an alif at the end)
            "ibdal_madd" | "ibdal_qasr" => &["wafi 114-115"],
            "ibdal_tawassut" => &["wafi 115"],
            "tashil_rawm_madd" | "tashil_rawm_qasr" => &["wafi 125-127"],
            "rasm_madd" | "rasm_tawassut" | "rasm_qasr" | "rasm_rawm_qasr" => &RASM,
            "rasm_ishmam_madd" | "rasm_ishmam_tawassut" | "rasm_ishmam_qasr" => &["budur 91-92", "wafi 119-120"],
            // (after a vowel)
            "ibdal" => &["wafi 110-112"],
            "ibdal_kasr_ha" => &["wafi 118"],
            "tashil_rawm" => &["wafi 126"],
            "rasm" | "rasm_rawm" | "rasm_ishmam" => &["budur 22, 142, 171, 218, 222"],
            // (mid, after an alif)
            "tashil_madd" | "tashil_qasr" => &["wafi 114"],
            // (after a sākin letter)
            "naql" => &["wafi 112-113"],
            "naql_qasr" => &["budur 146"],
            "naql_rawm" | "naql_ishmam" => &["wafi 112-113", "wafi 125"],
            "idgham" => &["wafi 115", "wafi 125"],
            "idgham_rawm" | "idgham_ishmam" => &["wafi 115", "wafi 125"],
            // (a vowelled hamzah after a vowel)
            "ibdal_ya" | "ibdal_waw" => &["wafi 116", "wafi 120"],
            "ibdal_alif" => &["budur 244", "budur 255", "budur 308"],
            "tashil" => &["wafi 116"],
            "hadhf" => &["wafi 121", "budur 34", "budur 47", "budur 72"],
            _ => &[],
        };
        pages.iter().for_each(|p| if !out.contains(p) { out.push(*p) });
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names() {
        let l = Labels::load(Path::new("..")).unwrap();
        let (own, from) = l.of("tashil", Some("hamzatayn")).unwrap();
        assert_eq!((from.as_str(), own.en.is_some()), ("hamzatayn", true));
        assert_eq!(l.of("tashil", None).unwrap().1, *l.0.iter().find(|t| t.1.wujuh.iter().any(|w| w.id == "tashil")).unwrap().0);
        let two = l.of("tashil+naql", Some(WAQF)).unwrap();
        assert_eq!(two.0.en.unwrap().split(" + ").count(), 2);
        assert!(l.of("no such value", Some(WAQF)).is_none() && l.of("tashil+no such value", Some(WAQF)).is_none());
        assert_eq!(waqf_pages("tashil+tashil"), ["wafi 116"]);
    }
}
