//! JSON with one text for one value, for what is hashed: the keys of every object by code point, no spaces, nothing but the
//! controls, quotes and backslashes escaped. The web app writes a page view the same way (`canonicalJSON` in `web/src/pack.ts`)
//! and compares the hash.
use crate::data::Res;
use serde::Serialize;

pub fn json(x: &(impl Serialize + ?Sized)) -> Res<String> {
    let mut v = serde_json::to_value(x).map_err(|e| e.to_string())?;
    v.sort_all_objects();
    Ok(v.to_string())
}

#[cfg(test)]
mod tests {
    use super::json;
    use serde_json::json;

    #[test]
    fn the_keys_are_sorted_at_every_depth() {
        let v = json!({"b": [1, {"z": null, "a": true}], "a": {"ي": 1, "ا": 2, "Z": 3, "\u{1f4d6}": 4, "\u{ffff}": 5}, "": []});
        let want = "{\"\":[],\"a\":{\"Z\":3,\"ا\":2,\"ي\":1,\"\u{ffff}\":5,\"\u{1f4d6}\":4},\"b\":[1,{\"a\":true,\"z\":null}]}";
        assert_eq!(json(&v).unwrap(), want);
        assert_eq!(json(&json!({"y": 1, "x": 2})), json(&json!({"x": 2, "y": 1})));
        assert_ne!(json(&json!({"y": 1, "x": 2})), json(&json!({"x": 1, "y": 2})));
    }

    #[test]
    fn only_what_must_be_is_escaped() {
        assert_eq!(json("ءَ\u{200f}/\"\\\n\u{1}").unwrap(), "\"ءَ\u{200f}/\\\"\\\\\\n\\u0001\"");
    }
}
