"""The hamz stratum of the new model (mushaf_model/hamz.py; docs/usul-model.md §5.3 (b), §8 "Hamz stratum").

The full proof is `python3 tools/model_parity.py`. Here, for each hamz rule, a place where the old engine applies it
(found from the old engine's own occurrences, never typed), the new pipeline equal there, and a broken parameter or a
broken input (a base word that lost a tag) that the comparison catches. No Arabic and no place is typed here.
"""
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_data.paths import SPINE
from mushaf_model import base as B
from tests.test_model_rules import _mushaf, one_test_per_case, spine, statuses, tamper
from tools import model_parity as P


_OCCURRENCES: dict = {}   # (rāwī, sūrah) → occurrences(rāwī, sūrah), for the process (warm_places fills it too)


def occurrences(rawi: str, sura: int) -> tuple:
    """The old engine's occurrences in a whole sūrah for the rāwī, as (word, category, the default value, the word's
    categories): what `places` reads, kept for the process (the old engine is not patched by any test here, and the
    cases of one rāwī scan the same sūrahs). Its reading of the sūrahs is most of a model test's time."""
    if (rawi, sura) not in _OCCURRENCES:
        _, _, _, _, _, occs, avail = _mushaf().prepare(rawi, str(sura))
        cats_at = {}
        for o in occs:
            cats_at.setdefault(o.word, set()).add(o.cat)
        _OCCURRENCES[rawi, sura] = tuple((o.word, o.cat, next(iter(avail[o.key or o.cat])), frozenset(cats_at[o.word]))
                                         for o in occs)
    return _OCCURRENCES[rawi, sura]


@lru_cache(maxsize=None)
def places(rawi: str, cats: tuple, value=None, also: str | None = None, n: int = 4) -> tuple:
    """Up to `n` āyāt (in different sūrahs) where the old engine has an occurrence of one of `cats` for the rāwī whose
    default value is `value` ("*": any; None: anything but the category's first wajh), on a word that also has an
    occurrence of `also` if given."""
    from mushaf_data.usul import WUJUH
    out = []
    for sura in range(1, 115):
        for word, cat, v, cats_at in occurrences(rawi, sura):
            if cat in cats and (also is None or also in cats_at):
                if value == "*" or ((v == value) if value else (v != WUJUH[cat][0])):
                    s, a = word.split(":")[:2]
                    out.append(f"{s}:{a}")
                    break
        if len(out) >= n:
            break
    if not out:
        raise AssertionError(f"no occurrence of {cats} for {rawi}")
    return tuple(out)


def place(rawi: str, cats: tuple, value=None) -> str:
    return places(rawi, cats, value)[0]


def differs(rawi, ref, t=None, choice=None) -> set:
    return {s for s, v in statuses(rawi, ref, choice, t=t).items() if v[0] == "differ"}


def case_name(case) -> str:
    """A case's name in its test's: the rule's keys and the rāwī."""
    return "_".join(case[0]) + "__" + case[1]


def warm_places(calls: list[tuple]) -> None:
    """`places(*call)` for each of `calls`, the old engine's sūrahs read in parallel: a forked process per rāwī reads
    his, and hands back the occurrences (`_OCCURRENCES`) it read. For tools/test.py's warm step (each model module's
    `warm()`), which then forks the test processes from here: they find them read. A place not found is left to the
    test that asks for it, which fails."""
    import os
    import pickle
    import tempfile
    by_rawi = {}
    for c in calls:
        by_rawi.setdefault(c[0], []).append(c)
    kids = []
    for group in by_rawi.values() if hasattr(os, "fork") else ():
        out = tempfile.TemporaryFile()
        pid = os.fork()
        if pid == 0:   # the child: its rāwī's places, then the occurrences it read, to the file
            code = 1
            try:
                had = set(_OCCURRENCES)
                for c in group:
                    try:
                        places(*c)
                    except AssertionError:
                        pass
                pickle.dump({k: v for k, v in _OCCURRENCES.items() if k not in had}, out)
                out.flush()
                code = 0
            finally:
                os._exit(code)
        kids.append((pid, out))
    for pid, out in kids:
        _, status = os.waitpid(pid, 0)
        if os.waitstatus_to_exitcode(status) == 0:
            out.seek(0)
            _OCCURRENCES.update(pickle.load(out))
        out.close()
    for c in calls:   # (here, from what the children read)
        try:
            places(*c)
        except AssertionError:
            pass


@spine
@one_test_per_case("CASES", "test_equal_and_broken", case_name)
class Rules(unittest.TestCase):
    """Each rule where the old engine applies it: equal, and a broken value differs (a test per case)."""

    CASES = [  # (rule's keys, rāwī, the broken value, the default value looked for: None = not the first wajh)
        (("ibdal_sakin",), "warsh", "tahqiq", None),
        (("ibdal_sakin_ayn",), "susi", "tahqiq", None),
        (("naql",), "warsh", "none", None),
        (("naql_word",), "warsh", "none", None),
        (("naql_listed",), "warsh", "none", None),
        (("hamzatayn",), "qalun", "tahqiq", None),
        (("hamzatayn_maksurah",), "hisham", "tashil", None),
        (("hamzatayn_listed",), "qalun", "single_hamza", None),
        (("hamzatayn_wasl",), "qalun", "wasl_tashil", "*"),
        (("hamzatayn_kal_fath",), "qalun", "tahqiq", None),
        (("hamzatayn_kal_kasr",), "warsh", "tahqiq", None),
        (("hamzatayn_kal_d3",), "bazzi", "tahqiq", None),
        (("hamz_mufrad_fa_damm",), "warsh", "tahqiq", None),
        (("hamz_mufrad_listed",), "ibn_wardan", "tahqiq", None),
        (("hadhf_damm",), "ibn_wardan", "tahqiq", None),
        (("sakt_huruf",), "ibn_wardan", "none", None),
    ]

    def _test_equal_and_broken(self, keys, rawi, broken, value):
        """Equal at every place found; the broken value differs at one at least (at some places another rule leaves
        the rule nothing to do: a ṣilah before the hamzah blocks the naql)."""
        refs = places(rawi, keys, value)
        for ref in refs:
            self.assertEqual(differs(rawi, ref), set(), ref)
        self.assertTrue(any(differs(rawi, ref, t=tamper(set(keys), broken)) for ref in refs), refs)

    def test_hafs_broken(self):
        """Ḥafṣ's own values give the spine (tools/model_parity.py part hafs); a broken one does not: his single hamzah
        of the listed words read as two, his tahqīq of a sākin hamzah as its ibdāl."""
        for keys, v in (({"hamzatayn_listed"}, "tahqiq"), ({"ibdal_sakin"}, "ibdal"), ({"naql"}, "naql")):
            with self.subTest(keys=keys):
                self.assertTrue(P.part_hafs([7], tamper=tamper(keys, v))["bad"])


@spine
class Order(unittest.TestCase):
    """Interactions the old engine wrote as special cases, which the new model gets from the order of strata."""

    def test_dropped_hamzah_makes_a_munfasil(self):
        """Abū ʿAmr drops the first of two hamzahs (isqāṭ): the madd before it is then the munfaṣil's, which the madd
        stratum finds after the hamz stratum (the old transform read the munfaṣil's choice): a broken munfaṣil value
        moves its sign."""
        ref = place("duri_abuamr", ("hamzatayn_kal_fath", "hamzatayn_kal_kasr"), "isqat_ula")
        self.assertEqual(differs("duri_abuamr", ref), set())
        self.assertTrue(differs("duri_abuamr", ref, t=tamper({"munfasil"}, "tawassut")))

    def test_silah_before_the_hamzah_blocks_the_naql(self):
        """Warsh's ṣilah of the mīm before a hamzah (stratum a) leaves no sākin for the naql (stratum b2) to move the
        vowel into (the old transform checked for a ṣilah letter): without the ṣilah the naql moves it."""
        ref = place("warsh", ("silah_mim_hamza",), "silah")
        self.assertEqual(differs("warsh", ref), set())
        self.assertTrue(differs("warsh", ref, t=tamper({"silah_mim_hamza"}, "sukun")))

    def test_naql_badal_glyph(self):
        """The alif a naql leaves of أٓ keeps its madd glyph unless the badal is qaṣr (the old naql read the badal's
        choice): the badal rule, after the naql, reads the alif. Equal under qaṣr and under ṭūl; a broken badal value
        moves the glyph."""
        refs = places("warsh", ("naql",), "naql", also="badal")
        for ref in refs:
            self.assertEqual(differs("warsh", ref), set(), ref)
            self.assertEqual(differs("warsh", ref, choice={"badal": "tul", "madd_arid": "ishba"}), set(), ref)
        self.assertTrue(any(differs("warsh", ref, t=tamper({"badal"}, "tul")) for ref in refs))


@spine
@one_test_per_case("LOST", "test_lost_tags", lambda case: case[0])
class BrokenInputs(unittest.TestCase):
    """A base word that lost a hamz tag: the rule that reads it misses its sites, and the comparison catches it (a test
    per tag)."""

    LOST = [  # (the tag lost, rāwī, the keys of the rule that reads it, the default value looked for)
        ("hamz_ayn", "warsh", ("ibdal_sakin_ayn",), "tahqiq"),
        ("fa_damm", "warsh", ("hamz_mufrad_fa_damm",), "*"),
        ("wasl_istifham", "warsh", ("hamzatayn_wasl",), "*"),
        ("hadhf_listed", "ibn_wardan", ("hadhf_damm",), "*"),
        ("hamzatayn_listed", "qalun", ("hamzatayn_listed",), None),
        ("fawatih", "ibn_wardan", ("sakt_huruf",), "*"),
    ]

    def _lose(self, tag):
        real = B.base

        def lost(slot):
            w = real(slot)
            return w.but([s.but(tags=s.tags - {tag}) for s in w])
        return mock.patch.object(B, "base", lost)

    def _test_lost_tags(self, tag, rawi, keys, value):
        ref = places(rawi, keys, value)[0] if tag != "hadhf_listed" else self._listed_hadhf()
        with self._lose(tag):
            self.assertTrue(differs(rawi, ref), ref)

    def _listed_hadhf(self):
        """An āyah of a hadhf_damm listed place that the tag alone reaches (no detector finds its hamzah)."""
        for slot in sorted(B._listed_hamz()["hadhf_listed"]):
            ref = ":".join(slot.split(":")[:2])
            if not differs("ibn_wardan", ref):
                with self._lose("hadhf_listed"):
                    if differs("ibn_wardan", ref):
                        return ref
        raise AssertionError("no listed hadhf place the tag alone reaches")


@spine
class Sites(unittest.TestCase):
    def test_hamz_sites_agree(self):
        """On a sample, every hamz rule's site is the old engine's occurrence, but where an earlier rule changed the
        word (the ṣilah before a hamzah, a dropped hamzah: «after R»)."""
        for rawi, ref in (("warsh", "2:1-40"), ("qalun", "2:1-40"), ("ibn_wardan", "2:1-20"), ("susi", "2:1-40")):
            sites = []
            P.compare(_mushaf(), rawi, ref, sites=sites)
            bad = [x for x in sites if x[1] not in ("muttasil", "munfasil", "badal") and " after " not in x[2]]
            self.assertEqual(bad, [], (rawi, ref))

    def test_a_broken_find_is_seen(self):
        """A broken input to the sites: every sākin hamzah given a vowel; the old engine has ibdal_sakin sites the new
        rule then misses."""
        real = B.base

        def broken(slot):
            w = real(slot)
            return w.but([s.but(sukun=False, vowel="a") if s.hamzah and s.sukun else s for s in w])
        sites = []
        with mock.patch.object(B, "base", broken):
            P.compare(_mushaf(), "qalun", "2:1-10", sites=sites)
        self.assertIn("ibdal_sakin", {x[1] for x in sites})


def warm() -> None:
    """The old engine's occurrences every case here looks its places up in (`occurrences`, about a minute of CPU in
    all for the model modules): tools/test.py calls this once, before it forks the test_model_* modules, so their
    tests share it instead of each reading the same sūrahs again."""
    warm_places([(rawi, keys, value) for keys, rawi, _, value in Rules.CASES]
                + [(rawi, keys, value) for _, rawi, keys, value in BrokenInputs.LOST]
                + [("duri_abuamr", ("hamzatayn_kal_fath", "hamzatayn_kal_kasr"), "isqat_ula"),   # (Order's)
                   ("warsh", ("silah_mim_hamza",), "silah"), ("warsh", ("naql",), "naql", "badal")])


def offences(src: str) -> list[str]:
    """A rāwī id, a slot, or an āyah in a string, in a module's code (comments and docstrings left out)."""
    import re
    from mushaf_data.ruwat import RUWAT
    code = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)
    return [r for r in RUWAT if re.search(rf"\b{r}\b", code)] + re.findall(r"\b\d+:\d+:\d+\b", code) + \
        re.findall(r"[\"']\d+:\d+", code)


class Source(unittest.TestCase):
    def test_hamz_rules_name_no_rawi_and_no_place(self):
        import inspect
        from mushaf_model import hamz
        self.assertEqual(offences(inspect.getsource(hamz)), [])

    def test_the_check_catches(self):
        """A broken input: a rule that names a rāwī, a slot and an āyah."""
        bad = 'if ctx.rawi == "warsh" and slot == "2:6:6" or ref == "7:123":\n    pass\n'
        found = offences(bad)
        self.assertIn("warsh", found)
        self.assertIn("2:6:6", found)
        self.assertIn("\"7:123", found)


if __name__ == "__main__":
    unittest.main()
