//! What changed between two sequences, the letters of a word before and after: the longest run they share is kept, the
//! earliest of its length, then the same on each side of it.

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Tag {
    Equal,
    Replace,
    Delete,
    Insert,
}

/// `a[a1..a2]` becomes `b[b1..b2]`.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Op {
    pub tag: Tag,
    pub a1: usize,
    pub a2: usize,
    pub b1: usize,
    pub b2: usize,
}

/// The longest run common to `a[al..ah]` and `b[bl..bh]`: (its start in `a`, in `b`, its length).
fn longest<T: PartialEq>(a: &[T], b: &[T], (al, ah, bl, bh): (usize, usize, usize, usize)) -> (usize, usize, usize) {
    let mut best = (al, bl, 0);
    let mut last = vec![0usize; bh - bl + 1]; // (at j+1: the length of the run that ends at a[i-1], b[j])
    for i in al..ah {
        let mut left = 0;
        for j in bl..bh {
            let k = if a[i] == b[j] { left + 1 } else { 0 };
            left = std::mem::replace(&mut last[j - bl + 1], k);
            if k > best.2 {
                best = (i + 1 - k, j + 1 - k, k);
            }
        }
    }
    best
}

pub fn opcodes<T: PartialEq>(a: &[T], b: &[T]) -> Vec<Op> {
    let mut blocks = vec![];
    if a == b {
        blocks.push((0, 0, a.len()));
    } else {
        let mut todo = vec![(0, a.len(), 0, b.len())];
        while let Some(r @ (al, ah, bl, bh)) = todo.pop() {
            let (i, j, k) = longest(a, b, r);
            if k > 0 {
                blocks.push((i, j, k));
                if al < i && bl < j {
                    todo.push((al, i, bl, j));
                }
                if i + k < ah && j + k < bh {
                    todo.push((i + k, ah, j + k, bh));
                }
            }
        }
        blocks.sort_unstable();
    }
    blocks.push((a.len(), b.len(), 0));
    let mut out: Vec<Op> = vec![];
    let (mut i, mut j) = (0, 0);
    for (x, y, k) in blocks {
        let tag = match (i < x, j < y) {
            (true, true) => Some(Tag::Replace),
            (true, false) => Some(Tag::Delete),
            (false, true) => Some(Tag::Insert),
            (false, false) => None,
        };
        if let Some(tag) = tag {
            out.push(Op { tag, a1: i, a2: x, b1: j, b2: y });
        }
        if k > 0 {
            // (two runs that touch are one)
            match out.last_mut() {
                Some(o) if o.tag == Tag::Equal && o.a2 == x && o.b2 == y => (o.a2, o.b2) = (x + k, y + k),
                _ => out.push(Op { tag: Tag::Equal, a1: x, a2: x + k, b1: y, b2: y + k }),
            }
        }
        (i, j) = (x + k, y + k);
    }
    out
}

/// The indices of `b` that differ from `a`: what is replaced or inserted, and for what is deleted the place where it stood
/// (the next, or the last).
pub fn changed<T: PartialEq>(a: &[T], b: &[T]) -> Vec<usize> {
    let mut out = vec![];
    for o in opcodes(a, b) {
        match o.tag {
            Tag::Equal => {}
            Tag::Delete => out.extend(b.len().checked_sub(1).map(|n| o.b1.min(n))),
            _ => out.extend(o.b1..o.b2),
        }
    }
    out
}

/// Where index `i` of `a` is in `b`.
pub fn carried<T: PartialEq>(a: &[T], b: &[T], i: usize) -> usize {
    let last = b.len().saturating_sub(1);
    match opcodes(a, b).into_iter().find(|o| o.a1 <= i && i < o.a2) {
        Some(o) if o.b2 > o.b1 => (o.b1 + i - o.a1).min(o.b1.max(o.b2 - 1)),
        Some(o) => o.b1.min(last),
        None => i.min(last),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ops(a: &str, b: &str) -> String {
        let letter = |o: &Op| match o.tag {
            Tag::Equal => '=',
            Tag::Replace => '~',
            Tag::Delete => '-',
            Tag::Insert => '+',
        };
        let one = |o: &Op| format!("{}{}{}", &a[o.a1..o.a2], letter(o), &b[o.b1..o.b2]);
        opcodes(a.as_bytes(), b.as_bytes()).iter().map(one).collect::<Vec<_>>().join(" ")
    }

    #[test]
    fn what_changed() {
        assert_eq!(ops("abxcd", "abcd"), "ab=ab x- cd=cd");
        assert_eq!(ops("qabxcd", "abycdf"), "q- ab=ab x~y cd=cd +f");
        assert_eq!(ops("abc", "xyz"), "abc~xyz");
        assert_eq!(ops("abc", "abc"), "abc=abc");
        assert_eq!([ops("", "ab"), ops("ab", ""), ops("", "")], ["+ab", "ab-", ""]);
    }

    /// The longest run first, though a shorter one comes before it; of two as long the earliest, in the first sequence and
    /// then in the second.
    #[test]
    fn which_run_is_kept() {
        assert_eq!(ops("axbcd", "bcda"), "ax- bcd=bcd +a");
        assert_eq!(ops("abcab", "ab"), "ab=ab cab-");
        assert_eq!(ops("ab", "abcab"), "ab=ab +cab");
        assert_eq!(ops("abab", "baba"), "+b aba=aba b-");
    }

    /// Of every two words of three letters up to five long: the steps cover both in order, a run kept is the same in both,
    /// a step that is not kept has something, and no two of a kind meet.
    #[test]
    fn the_steps_make_the_one_into_the_other() {
        let mut words = vec![vec![]];
        for n in 0..5 {
            let longer: Vec<Vec<u8>> = words.iter().filter(|w: &&Vec<u8>| w.len() == n)
                .flat_map(|w| b"abc".map(|c| [&w[..], &[c]].concat())).collect();
            words.extend(longer);
        }
        for a in &words {
            for b in &words {
                let (mut i, mut j, mut before) = (0, 0, None);
                for o in opcodes(a, b) {
                    assert_eq!((o.a1, o.b1), (i, j), "{a:?} {b:?}");
                    let (x, y) = (&a[o.a1..o.a2], &b[o.b1..o.b2]);
                    assert!(match o.tag {
                        Tag::Equal => x == y && !x.is_empty(),
                        Tag::Replace => !x.is_empty() && !y.is_empty(),
                        Tag::Delete => !x.is_empty() && y.is_empty(),
                        Tag::Insert => x.is_empty() && !y.is_empty(),
                    });
                    assert_ne!(before.replace(o.tag == Tag::Equal), Some(o.tag == Tag::Equal), "{a:?} {b:?}");
                    (i, j) = (o.a2, o.b2);
                }
                assert_eq!((i, j), (a.len(), b.len()));
            }
        }
    }

    #[test]
    fn the_places_that_changed() {
        let of = |a: &str, b: &str| changed(a.as_bytes(), b.as_bytes());
        assert_eq!(of("abc", "abc"), [0usize; 0]);
        assert_eq!(of("abc", "axc"), [1]);
        assert_eq!(of("ac", "abbc"), [1, 2]);
        // (what is left out is at the next letter, or at the last)
        assert_eq!(of("abc", "ac"), [1]);
        assert_eq!(of("abc", "ab"), [1]);
        assert_eq!(of("a", ""), [0usize; 0]);
    }

    #[test]
    fn where_a_place_went() {
        let of = |a: &str, b: &str| (0..=a.len()).map(|i| carried(a.as_bytes(), b.as_bytes(), i)).collect::<Vec<_>>();
        assert_eq!(of("abc", "xabc"), [1, 2, 3, 3]);
        assert_eq!(of("abc", "ac"), [0, 1, 1, 1]);
        assert_eq!(of("abcd", "axd"), [0, 1, 1, 2, 2]);
    }
}
