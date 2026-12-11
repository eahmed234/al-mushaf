"""Stage 3 (docs/history-usul-model.md, "Stage 3"): the packs built from the model take their validity from the relation
(render/validity.py), not from mushaf_data.constraints. Here, on a few pages read by the model's facade: the page's
`as_base` and constraint rows equal the old rows (render.pack PageReader._old_rows, mushaf_data.constraints) row for
row; the pack's rows agree with the relation in span scope on every combination (render.pack `_relation_proof`); the
catalogue's `relations` field; the whole reading's verdict of the validity vectors. Each check with a broken input it
catches: an `as_base` pair dropped, a row dropped, a tuple removed or altered (also on the stop row), a key with wujūh
that differ by page, the scope of a row flipped to the page's. No Arabic is typed here.
"""
import copy
import unittest
from functools import lru_cache

from mushaf_model import relations as RL
from mushaf_model.sources import SPINE

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")
# Warsh: p2 (badal × madd_arid), p8 (imala_alif_tanith without imala_ya: as_base), p214 (10:51:7's rows);
# Khallād: p32 (the stop row on the article's hamzah)
PAGES = (("warsh", 2), ("warsh", 8), ("warsh", 214), ("khallad", 32))


def _fresh() -> RL.Relations:
    return RL.Relations(*copy.deepcopy(RL.read_dir()))


def _row(R, rid):
    return next(r for r in R.implications + R.equalities if r["id"] == rid)


@lru_cache(maxsize=1)
def _m():
    from mushaf_model.api import Mushaf
    return Mushaf()


@lru_cache(maxsize=None)
def _page(rawi: str, page: int):
    """(keys, ref, stop, waqf labels, tied) of the page as render.pack.PageReader lists them, from the model."""
    from render import page as P
    from mushaf_model.api import tied
    m = _m()
    ref, stop = P.page_span(rawi, P.page_lines(page))
    sl, _, _, _, _, occs, avail = m.prepare(rawi, ref, stop)
    keys = [[k, list(v), "u"] for k, v in avail.items()]
    for s in sl:
        ts = m.farsh_texts(rawi, s)
        if len(ts) > 1:
            keys.append([f"farsh:{s}", list(ts), "f"])
    waqf = m.choices(rawi, ref, stop=stop).get("waqf")
    if waqf:
        keys.append(["waqf", list(waqf), "w"])
    return keys, ref, stop, waqf, tied(occs, avail)


def _old(rawi, page):
    from render.pack import PageReader
    keys, ref, _, waqf, _ = _page(rawi, page)
    r = object.__new__(PageReader)
    r.keys, r.ref = keys, ref
    return r._old_rows(_m(), rawi, keys, waqf)


def _new(rawi, page, R=None):
    from render import validity
    keys, ref, stop, _, _ = _page(rawi, page)
    return validity.page_rows(_m(), rawi, keys, ref, stop, R=R)


def _meta(rawi, page, R=None):
    keys, _, _, _, tied = _page(rawi, page)
    as_base, cons = _new(rawi, page, R)
    return {"page": page, "rawi": rawi, "keys": keys, "tied": tied, "as_base": as_base, "constraints": cons}


class AsBase(unittest.TestCase):
    def test_the_relation_holds_the_old_pairs(self):
        from mushaf_data.cases import SUBCATS
        self.assertEqual(RL.load().as_base(), {k: v[2] for k, v in SUBCATS.items() if v[2]})
        self.assertEqual(RL.load().as_base("warsh")["imala_alif_tanith"], "imala_ya")

    def test_a_pair_dropped_is_caught(self):
        from mushaf_data.cases import SUBCATS
        R = _fresh()
        del _row(R, "tied:imala_alif_tanith=imala_ya")["as_base"]
        self.assertNotEqual(R.as_base(), {k: v[2] for k, v in SUBCATS.items() if v[2]})


@spine
class PageRows(unittest.TestCase):
    """The rows the model build writes equal the old build's, row for row (as JSON: ids, cats, tuples, cites, order)."""

    def test_equal_to_the_old_rows(self):
        for rawi, page in PAGES:
            with self.subTest(rawi=rawi, page=page):
                self.assertEqual(_new(rawi, page), _old(rawi, page))
        self.assertTrue(_new("warsh", 8)[0], "p8 has an as_base key")
        self.assertTrue(any(c["cats"][-1] == "waqf" for c in _new("khallad", 32)[1]), "p32 has the stop row")

    def test_broken_rows_are_caught(self):
        def broken(rawi, page, f):
            R = _fresh()
            f(R)
            return _new(rawi, page, R) != _old(rawi, page)
        self.assertTrue(broken("warsh", 2, lambda R: R.implications.remove(_row(R, "warsh_badal_arid"))))
        self.assertTrue(broken("warsh", 2, lambda R: _row(R, "warsh_badal_arid")["allowed"].pop()))
        self.assertTrue(broken("warsh", 8, lambda R: _row(R, "tied:imala_alif_tanith=imala_ya").pop("as_base")))
        self.assertTrue(broken("khallad", 32, lambda R: _row(R, "khallad_sakt_al_waqf")["allowed"].pop()))


@spine
class SpanProof(unittest.TestCase):
    """render.pack's constraint proof on a model pack: the page's rows (`violated`) against the relation in span
    scope, every combination of the page's switchable keys and stop labels."""

    def _proof(self, rawi, page, meta=None):
        from render.pack import _relation_proof
        return _relation_proof(_m(), rawi, {page: meta or _meta(rawi, page)}, 4096, 2000)

    def test_agree(self):
        for rawi, page in PAGES:
            with self.subTest(rawi=rawi, page=page):
                r = self._proof(rawi, page)
                self.assertGreater(r["compared"], 0)
                self.assertEqual(r["mismatches"], 0, r["examples"])

    def test_a_row_dropped_or_altered_in_the_pack_is_caught(self):
        meta = copy.deepcopy(_meta("warsh", 2))
        meta["constraints"] = [c for c in meta["constraints"] if c["id"] != "warsh_badal_arid"]
        self.assertGreater(self._proof("warsh", 2, meta)["mismatches"], 0)
        meta = copy.deepcopy(_meta("warsh", 2))
        meta["constraints"][0]["allowed"] = meta["constraints"][0]["allowed"][1:]
        self.assertGreater(self._proof("warsh", 2, meta)["mismatches"], 0)
        meta = copy.deepcopy(_meta("khallad", 32))
        stop = next(c for c in meta["constraints"] if c["cats"][-1] == "waqf")
        stop["allowed"] = stop["allowed"] + [["none", meta["keys"][-1][1][0]]]
        self.assertGreater(self._proof("khallad", 32, meta)["mismatches"], 0)


def _cat(R=None):
    """A catalogue of Warsh's keys the rows name (render.validity reads `rawi`, `keys`, `tied`), each at the wujūh the
    statements give him; the first is the default."""
    keys = {"badal": ["qasr", "tawassut", "tul"], "madd_arid": ["qasr", "tawassut", "ishba"],
            "imala_ya": ["fath", "taqlil"], "imala_alif_tanith": ["fath", "taqlil"], "lin_hamz": ["tawassut", "tul"],
            "badal@10:51:7": ["qasr", "tawassut", "tul"], "badal@10:91:1": ["qasr", "tawassut", "tul"],
            "hamzatayn_wasl@10:51:7": ["wasl_ibdal_alif", "wasl_ibdal_qasr", "wasl_tashil"],
            "hamzatayn_wasl@10:91:1": ["wasl_ibdal_alif", "wasl_ibdal_qasr", "wasl_tashil"]}
    for s in ("7:20:10", "7:22:8", "7:26:8", "7:27:15", "20:121:5"):
        keys[f"lin_hamz@{s}"] = ["qasr", "tawassut"]
    rows = [{"key": k, "kind": "usul", "wujuh": [{"wajh": w} for w in ws], "switchable": k != "imala_alif_tanith",
             **({"tied_to": ["imala_ya"]} if k == "imala_alif_tanith" else {})} for k, ws in keys.items()]
    return {"rawi": "warsh", "keys": rows, "tied": {"imala_alif_tanith": ["imala_ya"]}}


class Reading(unittest.TestCase):
    def test_the_field(self):
        from render import validity
        f = validity.reading("warsh", _cat()["keys"])
        self.assertEqual(f["scope"], "reading")
        self.assertEqual(len(f["rows"]), 16)   # (the enforced implications over keys; the stop row stays with its pages)
        self.assertEqual(validity.reading("hafs", [])["rows"], [])
        self.assertEqual(validity.reading("khallad", [])["rows"], [])

    def test_a_key_whose_wujuh_vary_is_refused(self):
        from render import validity
        keys = _cat()["keys"]
        next(k for k in keys if k["key"] == "madd_arid")["wujuh_vary"] = [{"wujuh": ["qasr"], "pages": [1]}]
        with self.assertRaises(ValueError):
            validity.reading("warsh", keys)

    def test_the_whole_reading(self):
        """The 12 selections the site allows today and the whole reading refuses: līn ṭūl with 10:91:1's badal at its
        default (warsh_alan_lin_10_91_1 binds on no page); refused whatever is on the page."""
        from render import validity
        cat = _cat()
        ch = {"badal": "tul", "badal@10:51:7": "tul", "lin_hamz": "tul", "madd_arid": "ishba"}
        self.assertEqual(validity.judge("warsh", cat, ch, []), ["warsh_alan_lin_10_91_1"])
        self.assertEqual(validity.judge("warsh", cat, {**ch, "badal@10:91:1": "tul"}, []), [])
        self.assertEqual(validity.whole(cat, {"imala_ya": "taqlil"})["imala_alif_tanith"], "taqlil")
        # the scope flipped to the page's: the same selection, the span holding only the page's keys, passes
        R = RL.Relations(RL.load().rows("warsh")[0], [])
        whole = validity.whole(cat, ch)
        self.assertTrue(R.valid("warsh", whole, scope="span", span=["badal", "lin_hamz", "madd_arid"]))
        self.assertFalse(R.valid("warsh", whole, scope="reading"))


if __name__ == "__main__":
    unittest.main()
