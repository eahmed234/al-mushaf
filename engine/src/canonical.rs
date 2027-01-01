//! JSON with one text for one value, for what is hashed: the keys of every object by code point, no spaces, nothing but the
//! controls, quotes and backslashes escaped. The web app writes a page view the same way (`canonicalJSON` in `web/src/pack.ts`)
//! and compares the hash.
use crate::data::Res;
use serde::Serialize;
use serde_json::Value;
use sha2::{Digest, Sha256};

pub fn json(x: &(impl Serialize + ?Sized)) -> Res<String> {
    of_value(&serde_json::to_value(x).map_err(|e| e.to_string())?)
}

/// The same of what is JSON already.
pub fn of_value(v: &Value) -> Res<String> {
    let mut out = vec![];
    write(v, &mut out).map_err(|e| e.to_string())?;
    String::from_utf8(out).map_err(|e| e.to_string())
}

/// The SHA-256 in hexadecimal digits.
pub fn sha256(x: impl AsRef<[u8]>) -> String {
    Sha256::digest(x).iter().map(|b| format!("{b:02x}")).collect()
}

fn write(v: &Value, out: &mut Vec<u8>) -> serde_json::Result<()> {
    match v {
        Value::Object(o) => {
            let mut all: Vec<_> = o.iter().collect();
            all.sort_unstable_by_key(|x| x.0);
            out.push(b'{');
            for (i, (k, v)) in all.into_iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                serde_json::to_writer(&mut *out, k)?;
                out.push(b':');
                write(v, out)?;
            }
            out.push(b'}');
        }
        Value::Array(a) => {
            out.push(b'[');
            for (i, v) in a.iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                write(v, out)?;
            }
            out.push(b']');
        }
        _ => serde_json::to_writer(out, v)?,
    }
    Ok(())
}
