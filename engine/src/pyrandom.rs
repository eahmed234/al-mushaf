//! Python's `random.Random`, number for number: the samples, the proof's choices and the vectors under `render/` are
//! drawn from a seeded one, so a build that must give the same files has to draw the same numbers.
//!
//! What is here is what `render/` calls: a string or integer seed, `random`, `choice`, `sample`, `shuffle`,
//! `randrange(stop)`. The generator is MT19937 (`_randommodule.c`), the methods those of `Lib/random.py` (3.14).
//! `tests/pycompat.rs` holds all of it to the Python on the machine.

use foldhash::HashSet;

use sha2::{Digest, Sha512};

const N: usize = 624;
const M: usize = 397;

pub struct Random {
    mt: [u32; N],
    at: usize,
}

impl Random {
    /// `random.Random("...")` (version 2 seeding): the text's bytes with their SHA-512 after them, as one integer.
    pub fn from_text(seed: &str) -> Self {
        let mut bytes = seed.as_bytes().to_vec();
        let digest = Sha512::digest(&bytes);
        bytes.extend_from_slice(&digest);
        Self::from_big_endian(&bytes)
    }

    /// `random.Random(7)`: the absolute value, as Python takes it.
    pub fn from_int(seed: i64) -> Self {
        Self::from_big_endian(&seed.unsigned_abs().to_be_bytes())
    }

    /// The integer's 32-bit words, lowest first and none above its highest bit (one word for 0), as `init_by_array`'s key.
    fn from_big_endian(bytes: &[u8]) -> Self {
        let mut key: Vec<u32> = bytes
            .rchunks(4)
            .map(|c| c.iter().fold(0, |x, &b| x << 8 | u32::from(b)))
            .collect();
        while key.len() > 1 && key.last() == Some(&0) {
            key.pop();
        }
        Self::init_by_array(&key)
    }

    fn init_genrand(seed: u32) -> Self {
        let mut mt = [0u32; N];
        mt[0] = seed;
        for i in 1..N {
            mt[i] = 1_812_433_253u32
                .wrapping_mul(mt[i - 1] ^ mt[i - 1] >> 30)
                .wrapping_add(i as u32);
        }
        Self { mt, at: N }
    }

    fn init_by_array(key: &[u32]) -> Self {
        let mut r = Self::init_genrand(19_650_218);
        let mt = &mut r.mt;
        let (mut i, mut j) = (1, 0);
        for _ in 0..N.max(key.len()) {
            mt[i] = (mt[i] ^ (mt[i - 1] ^ mt[i - 1] >> 30).wrapping_mul(1_664_525))
                .wrapping_add(key[j])
                .wrapping_add(j as u32);
            i += 1;
            j += 1;
            if i >= N {
                mt[0] = mt[N - 1];
                i = 1;
            }
            if j >= key.len() {
                j = 0;
            }
        }
        for _ in 0..N - 1 {
            mt[i] = (mt[i] ^ (mt[i - 1] ^ mt[i - 1] >> 30).wrapping_mul(1_566_083_941))
                .wrapping_sub(i as u32);
            i += 1;
            if i >= N {
                mt[0] = mt[N - 1];
                i = 1;
            }
        }
        mt[0] = 0x8000_0000;
        r
    }

    fn next_u32(&mut self) -> u32 {
        if self.at >= N {
            for k in 0..N {
                let y = self.mt[k] & 0x8000_0000 | self.mt[(k + 1) % N] & 0x7fff_ffff;
                self.mt[k] =
                    self.mt[(k + M) % N] ^ y >> 1 ^ if y & 1 == 1 { 0x9908_b0df } else { 0 };
            }
            self.at = 0;
        }
        let mut y = self.mt[self.at];
        self.at += 1;
        y ^= y >> 11;
        y ^= y << 7 & 0x9d2c_5680;
        y ^= y << 15 & 0xefc6_0000;
        y ^ y >> 18
    }

    /// `random()`: a float in [0, 1).
    pub fn random(&mut self) -> f64 {
        let a = f64::from(self.next_u32() >> 5);
        let b = f64::from(self.next_u32() >> 6);
        (a * 67_108_864.0 + b) / 9_007_199_254_740_992.0
    }

    /// `getrandbits(bits)` for 1 to 64 bits.
    fn bits(&mut self, bits: u32) -> u64 {
        if bits <= 32 {
            return u64::from(self.next_u32() >> (32 - bits));
        }
        let low = u64::from(self.next_u32());
        low | u64::from(self.next_u32() >> (64 - bits)) << 32
    }

    /// `randrange(stop)`: an integer in [0, stop). Panics for 0, as Python raises.
    pub fn randrange(&mut self, stop: usize) -> usize {
        assert!(stop > 0, "empty range for randrange()");
        let stop = stop as u64;
        let bits = u64::BITS - stop.leading_zeros();
        loop {
            let r = self.bits(bits);
            if r < stop {
                return r as usize;
            }
        }
    }

    /// `choice(seq)`. Panics for an empty one, as Python raises.
    pub fn choice<'a, T>(&mut self, seq: &'a [T]) -> &'a T {
        &seq[self.randrange(seq.len())]
    }

    /// `shuffle(x)`, in place.
    pub fn shuffle<T>(&mut self, x: &mut [T]) {
        for i in (1..x.len()).rev() {
            x.swap(i, self.randrange(i + 1));
        }
    }

    /// `sample(population, k)`, in the order drawn. Panics for k above the population, as Python raises.
    pub fn sample<T: Clone>(&mut self, population: &[T], k: usize) -> Vec<T> {
        let n = population.len();
        assert!(k <= n, "Sample larger than population");
        // which of Python's two ways it takes decides how many numbers are drawn, so the bound is Python's
        let mut small = 21;
        if k > 5 {
            small += 4usize.pow((((k * 3) as f64).ln() / 4f64.ln()).ceil() as u32);
        }
        if n <= small {
            let mut pool: Vec<usize> = (0..n).collect();
            return (0..k)
                .map(|i| {
                    let j = self.randrange(n - i);
                    let got = pool[j];
                    pool[j] = pool[n - i - 1];
                    population[got].clone()
                })
                .collect();
        }
        let mut seen = HashSet::with_capacity_and_hasher(k, Default::default());
        (0..k)
            .map(|_| {
                let mut j = self.randrange(n);
                while !seen.insert(j) {
                    j = self.randrange(n);
                }
                population[j].clone()
            })
            .collect()
    }
}
