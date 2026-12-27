//! Numbers drawn from a seed: which readings the proof tries, which pages have their stops read again, and the cases written
//! for the other clients. The same seed draws the same, so a fault that a build finds is found again. (SplitMix64.)
use sha2::{Digest, Sha256};

pub struct Random(u64);

impl Random {
    pub fn new(seed: &str) -> Random {
        let h = Sha256::digest(seed);
        Random(h.iter().take(8).fold(0, |x, b| x << 8 | u64::from(*b)))
    }

    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut x = self.0;
        x = (x ^ x >> 30).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        x = (x ^ x >> 27).wrapping_mul(0x94d0_49bb_1331_11eb);
        x ^ x >> 31
    }

    /// A number under `n`, which is not 0.
    pub fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }

    /// True with probability `p`.
    pub fn chance(&mut self, p: f64) -> bool {
        ((self.next() >> 11) as f64) < p * (1u64 << 53) as f64
    }

    /// One of a list that is not empty.
    pub fn choice<'a, T>(&mut self, of: &'a [T]) -> &'a T {
        &of[self.below(of.len())]
    }

    pub fn shuffle<T>(&mut self, x: &mut [T]) {
        for i in (1..x.len()).rev() {
            x.swap(i, self.below(i + 1));
        }
    }

    /// `n` different items of a list, or all of a shorter one.
    pub fn sample<T: Clone>(&mut self, of: &[T], n: usize) -> Vec<T> {
        let mut all = of.to_vec();
        self.shuffle(&mut all);
        all.truncate(n);
        all
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_seed_draws_the_same_and_another_does_not() {
        let draw = |seed: &str| {
            let mut r = Random::new(seed);
            (0..20).map(|_| r.below(1000)).collect::<Vec<_>>()
        };
        assert_eq!(draw("7:warsh"), draw("7:warsh"));
        assert_ne!(draw("7:warsh"), draw("7:qalun"));
        assert_ne!(draw(""), draw("a"));
    }

    #[test]
    fn every_number_is_drawn_about_as_often() {
        let (mut r, mut n) = (Random::new("even"), [0; 7]);
        (0..70_000).for_each(|_| n[r.below(7)] += 1);
        assert!(n.iter().all(|n| (9_500..10_500).contains(n)), "{n:?}");
        for (p, of) in [(0.0, 0..=0), (0.6, 5_800..=6_200), (1.0, 10_000..=10_000)] {
            let n = (0..10_000).filter(|_| r.chance(p)).count();
            assert!(of.contains(&n), "{p}: {n}");
        }
    }

    #[test]
    fn a_sample_has_no_item_twice_and_a_shuffle_keeps_them_all() {
        let (mut r, all) = (Random::new("sample"), (0..50).collect::<Vec<_>>());
        for n in [0, 1, 4, 50, 60] {
            let mut got = r.sample(&all, n);
            got.sort_unstable();
            got.dedup();
            assert_eq!(got.len(), n.min(50));
        }
        let mut x = all.clone();
        r.shuffle(&mut x);
        assert_ne!(x, all);
        x.sort_unstable();
        assert_eq!(x, all);
    }
}
