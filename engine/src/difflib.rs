//! The differences between two sequences as Python's `difflib.SequenceMatcher(None, a, b, autojunk=False)` finds them: the
//! longest common run first, the earliest of its length, then the same on each side of it.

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
