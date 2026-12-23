"""Every farsh reading offered to a rāwī is one the book's own option gives him.

A default is held by the record, the prints and KFGQPC; a second way is held by nothing but its page. So each group of
data/farsh_text is set beside the options of data/farsh_books it says it comes from (`from`): one of them must name the
rāwī, and an ikhtilās of the option must be an ikhtilās of the text. (wafi 203: al-Dūrī's sukūn and ikhtilās, no full
ḍammah, at 7:157:13, 3:80:8 and 6:109:16.) `NO_SOURCE` are the groups with no `from`."""
import copy
import unittest

from mushaf_core import farsh
from mushaf_core.paths import DATA
from mushaf_core.yamlio import load_cached as load
from mushaf_model.api import Mushaf

NO_SOURCE = {"17:23:19", "21:45:7", "21:67:1", "46:17:4"}


def problems(texts: dict, books: list) -> list[str]:
    out = []
    for slot, e in texts.items():
        for g in e.get("groups") or []:
            options = [o for o in farsh.options(slot, books) if farsh.ref(o) in g["from"]]
            if not options:
                if slot not in NO_SOURCE:
                    out.append(f"{slot}: a reading with no option behind it")
                continue
            partial = (g.get("feature") or {}).get("name") == "ikhtilas"
            for r in g["readers"]:
                his = [o["reading"] for o in options if r in o["readers"] or r in (o.get("khulf") or [])]
                if not his:
                    out.append(f"{slot}: {r} has a reading none of its options gives him")
                elif partial != any("اختلاس" in x or "إخفاء" in x for x in his):
                    out.append(f"{slot}: {r}'s ikhtilās is in the option or in the text, not in both")
    return out


class FarshOptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suras = {f.stem: (load(f) or {}, load(DATA / "farsh_books" / f.name) or [])
                     for f in sorted((DATA / "farsh_text").glob("[0-9]*.yaml"))}

    def test_every_reading_is_its_options(self):
        self.assertGreater(len(self.suras), 100)
        self.assertEqual([p for t, b in self.suras.values() for p in problems(t, b)], [])

    def planted(self, change) -> list[str]:
        texts, books = self.suras["007"]
        e = copy.deepcopy(texts["7:157:13"])
        change(e["groups"])
        return problems({"7:157:13": e}, books)

    def test_planted_third_way_is_seen(self):
        """The slip itself: the full vowel's group names al-Dūrī too."""
        self.assertEqual(self.planted(lambda g: None), [])
        full = lambda g: next(x for x in g if x.get("base"))["readers"].append("duri_abuamr")
        self.assertEqual(self.planted(full), ["7:157:13: duri_abuamr has a reading none of its options gives him"])

    def test_planted_full_vowel_for_an_ikhtilas_is_seen(self):
        bare = lambda g: next(x for x in g if x.get("feature")).pop("feature")
        self.assertEqual(self.planted(bare), ["7:157:13: duri_abuamr's ikhtilās is in the option or in the text, not in both"])


class UsulOptions(unittest.TestCase):
    """What the same audit found in the uṣūl: two words a ruling on their sisters had passed over (2026-11-26), and two
    ways both books give of which one was offered."""
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def ways(self, rawi: str, ayah: str, key: str) -> list[str]:
        return next((list(v) for k, v in self.m.choices(rawi, ayah).items() if k.startswith(key)), [])

    def test_ibn_jammaz_27_28(self):
        """idah 72, 77 and budur 235: Abū Jaʿfar's sukūn alone; the ishbāʿ of idah 72 is that of 24:52."""
        self.assertEqual(self.ways("ibn_jammaz", "27:28", "silah_ha_listed@27:28:4"), ["sukun"])
        other = next(w for w in self.m.read("ibn_jammaz", "24:52") if w.slot == "24:52:7")
        self.assertEqual([list(r.wujuh) for r in other.rules if r.cat.startswith("silah_ha_listed")], [["silah"]])
        self.assertEqual(self.ways("hisham", "27:28", "silah_ha_listed@27:28:4"), ["none", "silah"])  # a real khulf is seen

    def test_ibn_wardan_alan(self):
        """budur 145-146: Ibn Wardān's three ways in āl-āna are Qālūn's; Ibn Jammāz, with no naql, has two."""
        for ayah in ("10:51", "10:91"):
            three = ["wasl_ibdal_alif", "wasl_ibdal_qasr", "wasl_tashil"]
            self.assertEqual(self.ways("ibn_wardan", ayah, "hamzatayn_wasl"), three)
            self.assertEqual(self.ways("qalun", ayah, "hamzatayn_wasl"), three)
            self.assertEqual(self.ways("ibn_jammaz", ayah, "hamzatayn_wasl"), ["wasl_ibdal_alif", "wasl_tashil"])

    def test_qalun_2_186(self):
        """wafi 196, budur 46: Qālūn drops the two yāʾs, or keeps both in waṣl; never one of them alone."""
        first, second = "ya_zaida_listed@2:186:9", "ya_zaida_listed@2:186:11"
        self.assertEqual(self.ways("qalun", "2:186", first), ["dropped", "kept_wasl"])
        kept = lambda choice: [w.slot for w in self.m.read("qalun", "2:186", choice)
                               if w.slot in ("2:186:9", "2:186:11") and "\u06e6" in w.text]
        self.assertEqual(kept({}), [])
        self.assertEqual(kept({first: "kept_wasl"}), ["2:186:9", "2:186:11"])
        self.assertEqual(kept({first: "kept_wasl", second: "dropped"}), ["2:186:9", "2:186:11"])


if __name__ == "__main__":
    unittest.main()
