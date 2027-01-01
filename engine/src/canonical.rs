//! JSON with one text for one value, for what is hashed: the keys of every object by code point, no spaces, nothing but the
//! controls, quotes and backslashes escaped. The web app writes a page view the same way (`canonicalJSON` in `web/src/pack.ts`)
//! and compares the hash.
use crate::data::Res;
use serde::Serialize;
use serde::ser::{self, Serializer};
use serde_json::{Error, Value};
use sha2::{Digest, Sha256};
use std::borrow::Cow;

pub fn json(x: &(impl Serialize + ?Sized)) -> Res<String> {
    let mut out = vec![];
    x.serialize(Direct(&mut out)).map_err(|e| e.to_string())?;
    String::from_utf8(out).map_err(|e| e.to_string())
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

// --- straight from the value ------------------------------------------------------------------------------------------------

/// Writes what [`write`] writes of the same value with no [`Value`] made in between, which for the record's readings is most
/// of the work.
struct Direct<'a>(&'a mut Vec<u8>);

/// A list; `1`: the brackets that close it.
struct Items<'a>(&'a mut Vec<u8>, &'static [u8]);
impl Items<'_> {
    fn item(&mut self, v: &(impl Serialize + ?Sized)) -> Result<(), Error> {
        if !matches!(self.0.last(), Some(b'[')) {
            self.0.push(b',');
        }
        v.serialize(Direct(self.0))
    }
}

/// An object: its members are written as they come, each with its key, and put in order at its end.
struct Members<'a> {
    out: &'a mut Vec<u8>,
    start: usize,
    /// Each key, and where its member ends.
    at: Vec<(Cow<'static, str>, usize)>,
    close: &'static [u8],
}
impl<'a> Members<'a> {
    fn new(out: &'a mut Vec<u8>, close: &'static [u8]) -> Self {
        Members { start: out.len(), out, at: vec![], close }
    }
    fn key(&mut self, k: Cow<'static, str>) -> Result<(), Error> {
        serde_json::to_writer(&mut *self.out, &k)?;
        self.out.push(b':');
        self.at.push((k, 0));
        Ok(())
    }
    fn value(&mut self, v: &(impl Serialize + ?Sized)) -> Result<(), Error> {
        v.serialize(Direct(self.out))?;
        self.at.last_mut().expect("a value has a key").1 = self.out.len();
        Ok(())
    }
    fn close(self) {
        let written = self.out.split_off(self.start);
        let mut from = 0;
        let mut all: Vec<(&str, &[u8])> = vec![];
        for (k, to) in &self.at {
            let to = to - self.start;
            all.push((k, &written[from..to]));
            from = to;
        }
        all.sort_by_key(|x| x.0);
        self.out.push(b'{');
        for (i, (_, member)) in all.into_iter().enumerate() {
            if i > 0 {
                self.out.push(b',');
            }
            self.out.extend_from_slice(member);
        }
        self.out.extend_from_slice(self.close);
    }
}

macro_rules! plain {
    ($($name:ident: $t:ty,)*) => { $(fn $name(self, v: $t) -> Result<(), Error> { serde_json::to_writer(self.0, &v) })* };
}
impl<'a> Serializer for Direct<'a> {
    type Ok = ();
    type Error = Error;
    type SerializeSeq = Items<'a>;
    type SerializeTuple = Items<'a>;
    type SerializeTupleStruct = Items<'a>;
    type SerializeTupleVariant = Items<'a>;
    type SerializeMap = Members<'a>;
    type SerializeStruct = Members<'a>;
    type SerializeStructVariant = Members<'a>;

    plain! {
        serialize_bool: bool, serialize_i8: i8, serialize_i16: i16, serialize_i32: i32, serialize_i64: i64,
        serialize_u8: u8, serialize_u16: u16, serialize_u32: u32, serialize_u64: u64, serialize_f64: f64,
        serialize_char: char, serialize_str: &str, serialize_bytes: &[u8],
    }
    // (a number of JSON is an f64)
    fn serialize_f32(self, v: f32) -> Result<(), Error> {
        self.serialize_f64(v.into())
    }
    fn serialize_none(self) -> Result<(), Error> {
        self.serialize_unit()
    }
    fn serialize_some<T: Serialize + ?Sized>(self, v: &T) -> Result<(), Error> {
        v.serialize(self)
    }
    fn serialize_unit(self) -> Result<(), Error> {
        self.0.extend_from_slice(b"null");
        Ok(())
    }
    fn serialize_unit_struct(self, _: &'static str) -> Result<(), Error> {
        self.serialize_unit()
    }
    fn serialize_unit_variant(self, _: &'static str, _: u32, v: &'static str) -> Result<(), Error> {
        self.serialize_str(v)
    }
    fn serialize_newtype_struct<T: Serialize + ?Sized>(self, _: &'static str, v: &T) -> Result<(), Error> {
        v.serialize(self)
    }
    fn serialize_newtype_variant<T: Serialize + ?Sized>(self, _: &'static str, _: u32, k: &'static str, v: &T) -> Result<(), Error> {
        let mut m = Members::new(self.0, b"}");
        m.key(k.into())?;
        m.value(v)?;
        m.close();
        Ok(())
    }
    fn serialize_seq(self, _: Option<usize>) -> Result<Items<'a>, Error> {
        self.0.push(b'[');
        Ok(Items(self.0, b"]"))
    }
    fn serialize_tuple(self, n: usize) -> Result<Items<'a>, Error> {
        self.serialize_seq(Some(n))
    }
    fn serialize_tuple_struct(self, _: &'static str, n: usize) -> Result<Items<'a>, Error> {
        self.serialize_seq(Some(n))
    }
    fn serialize_tuple_variant(self, _: &'static str, _: u32, k: &'static str, _: usize) -> Result<Items<'a>, Error> {
        self.0.push(b'{');
        serde_json::to_writer(&mut *self.0, k)?;
        self.0.extend_from_slice(b":[");
        Ok(Items(self.0, b"]}"))
    }
    fn serialize_map(self, _: Option<usize>) -> Result<Members<'a>, Error> {
        Ok(Members::new(self.0, b"}"))
    }
    fn serialize_struct(self, _: &'static str, _: usize) -> Result<Members<'a>, Error> {
        self.serialize_map(None)
    }
    fn serialize_struct_variant(self, _: &'static str, _: u32, k: &'static str, _: usize) -> Result<Members<'a>, Error> {
        self.0.push(b'{');
        serde_json::to_writer(&mut *self.0, k)?;
        self.0.push(b':');
        Ok(Members::new(self.0, b"}}"))
    }
}

macro_rules! items {
    ($($t:ident: $f:ident,)*) => { $(impl ser::$t for Items<'_> {
        type Ok = ();
        type Error = Error;
        fn $f<T: Serialize + ?Sized>(&mut self, v: &T) -> Result<(), Error> {
            self.item(v)
        }
        fn end(self) -> Result<(), Error> {
            self.0.extend_from_slice(self.1);
            Ok(())
        }
    })* };
}
items! { SerializeSeq: serialize_element, SerializeTuple: serialize_element, SerializeTupleStruct: serialize_field, SerializeTupleVariant: serialize_field, }

macro_rules! members {
    ($($t:ident,)*) => { $(impl ser::$t for Members<'_> {
        type Ok = ();
        type Error = Error;
        fn serialize_field<T: Serialize + ?Sized>(&mut self, k: &'static str, v: &T) -> Result<(), Error> {
            self.key(k.into())?;
            self.value(v)
        }
        fn end(self) -> Result<(), Error> {
            self.close();
            Ok(())
        }
    })* };
}
members! { SerializeStruct, SerializeStructVariant, }
impl ser::SerializeMap for Members<'_> {
    type Ok = ();
    type Error = Error;
    fn serialize_key<T: Serialize + ?Sized>(&mut self, k: &T) -> Result<(), Error> {
        // (a key is a string, a slot or a number: its JSON, out of its quotes)
        let k = match serde_json::to_value(k)? {
            Value::String(s) => s,
            v => v.to_string(),
        };
        self.key(k.into())
    }
    fn serialize_value<T: Serialize + ?Sized>(&mut self, v: &T) -> Result<(), Error> {
        self.value(v)
    }
    fn end(self) -> Result<(), Error> {
        self.close();
        Ok(())
    }
}
