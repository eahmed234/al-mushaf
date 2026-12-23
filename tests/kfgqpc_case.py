"""The KFGQPC check over a sūrah, for the test modules that hold the engine to it (not a test module itself).

`assertAgrees` is stricter than "checks.api lists no difference at the slot": checks.api never lists a slot it could not
align, a slot with no text, or a slot where any one switch of the rāwī's wujūh gives KFGQPC's form, so a wrong default
would pass. Here the slot must be aligned, its status `agree`, and the DEFAULT reading's key KFGQPC's word's key.
`assertCaught` is the planted twin: with a wrong wajh planted at the slot (`plant`), the default reading is no longer
KFGQPC's word."""
import unittest


def plant(rawi: str, slot: str, key: str, values: list[str]):
    """The engine over statements that give the rāwī `values` for `key` at the slot (a wrong wajh planted, or the rule's own
    wajh planted out): a statement of that one place, in the stead of any the key has there."""
    from mushaf_model.sources import load_yaml
    from mushaf_model.statements import DIR, META

    from .shared import planted

    def edit(rows: list[dict]) -> None:
        for r in rows:
            at = (r.get("where") or {}).get("place") or []
            if r["rule"] == key and slot in at:
                r["where"]["place"] = [s for s in at if s != slot]
        rows.append({"id": "planted", "rule": key, "kind": "listed", "where": {"place": [slot]}, "values": {rawi: values}})
    file = next(f.name for f in sorted(DIR.glob("*.yaml"))
                if f.name not in META and any(r["rule"] == key for r in load_yaml(f) or []))
    return planted({f"statements/{file}": edit})


def default_text(m, rawi: str, slot: str, besides: dict | None = None):
    """The rāwī's default reading of the slot, read joined to the next word (as checks.api reads a sūrah). `besides`: another
    category set to the wajh KFGQPC reads throughout (its munfaṣil, say), where that is not the rule under test."""
    su, ay = slot.split(":")[:2]
    return next(w.text for w in m.read(rawi, f"{su}:{ay}", choice=besides, stop=False) if w.slot == slot)


class KFGQPCCase(unittest.TestCase):
    """The KFGQPC check over a sūrah for a rāwī: the slots where the model's reading differs."""

    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def diffs(self, rawi, surah=2):
        from .shared import kfgqpc_check  # checks.api.check, once per process
        r = kfgqpc_check(rawi, surah, self.m)
        return {x[1] for x in r["rows"]}

    def assertAgrees(self, rawi, slot, besides=None):
        """checks.api aligned the slot, gave it status `agree`, and the default reading is KFGQPC's word (vowel-aware key);
        `besides` as in default_text."""
        from checks.kfgqpc import key, keys

        from .shared import kfgqpc_check
        st = kfgqpc_check(rawi, int(slot.split(":")[0]), self.m)["status"].get(slot)
        self.assertIsNotNone(st, f"{rawi} {slot}: not aligned with KFGQPC, or no text")
        self.assertEqual(st[0], "agree", (rawi, slot, st))
        t = default_text(self.m, rawi, slot, besides)
        self.assertIn(key(t or ""), keys(st[1]), f"{rawi} {slot}: default {t} against KFGQPC's {st[1]}")

    def assertCaught(self, rawi, slot, planted, besides=None):
        """With the planted statement in place, the default reading of the slot is no longer KFGQPC's word."""
        from .shared import same_as_kfgqpc
        with planted as m:
            t = default_text(m, rawi, slot, besides)
            self.assertFalse(same_as_kfgqpc(t, rawi, slot), f"{rawi} {slot}: the plant left {t}")
