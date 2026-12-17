"""tools/recorded.py: the model's recorded output (tests/recorded/model.json), checked.

`check --quick` reads the fixed subset QUICK (every key of data/statements/keys.yaml but those of UNRECORDED is a rule of
some row of it: `uncovered`), compares its hashes with the record, and so fails if a rule or a statement changes a word, a
mark, a choice or any other reading of those sūrahs. Each broken input below changes one rule or one statement in this
process and must fail the check at the (rāwī, sūrah) that reads it, and only there. No Arabic is typed here.
"""
import argparse
import dataclasses
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import needs
from tools import recorded as R

ROOT = Path(__file__).resolve().parent.parent

# The quick subset and the keys no row records, as literals (pinned 2026-12-14 from tools/recorded.py): shrinking or
# growing either needs an edit here, with the reason in the commit. A key leaving UNRECORDED means a row now holds it.
QUICK_LITERAL = [
    ("bazzi", 44), ("susi", 36), ("bazzi", 54), ("bazzi", 91), ("bazzi", 17), ("susi", 83), ("hisham", 21), ("susi", 67),
    ("bazzi", 20), ("hisham", 33), ("shuba", 19), ("susi", 48), ("susi", 51), ("susi", 28), ("bazzi", 22), ("bazzi", 29),
    ("shuba", 27), ("bazzi", 23), ("qalun", 108), ("warsh", 103), ("warsh", 114),
    ("khalaf_an_hamzah", 105), ("khallad", 108), ("hisham", 14),
]
UNRECORDED_LITERAL = {"count", "dabt", "waqf_hamz", "madd_lazim", "madd_lazim_harfi", "taghliz_lam", "tarqiq_ra", "hamzatayn_waqf",
                      "imala_listed_stop"}

# A few small rows where the broken inputs below show: bazzi 106 and 44 read the ṣilah of the mīm and the muttaṣil madd,
# qalun 108 the munfaṣil with two values, warsh 114 has non-default readings and reads neither.
SMALL = [("bazzi", 106), ("bazzi", 44), ("qalun", 108), ("warsh", 114)]


def read(pairs, record):
    """The rows for `pairs` read in this process, with the model's memo emptied before and after (a broken input must not
    be read from, or left in, the memo)."""
    from mushaf_model import records
    with records.fresh():
        return R.run(pairs, 1, record)


def failing(pairs, record):
    return {b["row"]: b["parts"] for b in R.compare(read(pairs, record), record)}


def without_act(name):
    """The model's rules with one rule's `act` a no-op (rules.act_none), patched where records and choices read them."""
    from mushaf_model import choices, records, rules
    new = tuple(dataclasses.replace(r, act=rules.act_none) if r.name == name else r for r in rules.RULES)
    assert any(r.name == name for r in rules.RULES)
    return [mock.patch.object(records, "RULES", new), mock.patch.object(choices, "RULES", new)]


class Patches:
    """`with Patches(list of patches):` enters all of them."""
    def __init__(self, ps):
        self.ps = ps

    def __enter__(self):
        for p in self.ps:
            p.start()

    def __exit__(self, *a):
        for p in reversed(self.ps):
            p.stop()


def drift(quick, unrecorded) -> list[str]:
    """How `quick` and the keys of `unrecorded` differ from the literals above (empty when they are the same)."""
    out = []
    if list(quick) != QUICK_LITERAL:
        out.append(f"QUICK dropped {[r for r in QUICK_LITERAL if r not in quick]}, added {[r for r in quick if r not in QUICK_LITERAL]}"
                   if set(quick) != set(QUICK_LITERAL) else "QUICK is in another order")
    if set(unrecorded) != UNRECORDED_LITERAL:
        out.append(f"UNRECORDED dropped {sorted(UNRECORDED_LITERAL - set(unrecorded))}, added {sorted(set(unrecorded) - UNRECORDED_LITERAL)}")
    return out


class Lists(unittest.TestCase):
    def test_quick_and_unrecorded_are_the_literals_of_this_file(self):
        self.assertEqual(drift(R.QUICK, R.UNRECORDED), [])

    def test_planted_changes_are_named(self):
        """A broken input each: a row dropped, a row added, the rows reordered, a key added, a key dropped."""
        self.assertEqual(drift(R.QUICK[:-1], R.UNRECORDED), ["QUICK dropped [('hisham', 14)], added []"])
        self.assertEqual(drift([*R.QUICK, ("qalun", 1)], R.UNRECORDED), ["QUICK dropped [], added [('qalun', 1)]"])
        self.assertEqual(drift(R.QUICK[1:] + R.QUICK[:1], R.UNRECORDED), ["QUICK is in another order"])
        self.assertEqual(drift(R.QUICK, {**R.UNRECORDED, "imala": "x"}), ["UNRECORDED dropped [], added ['imala']"])
        self.assertEqual(drift(R.QUICK, {k: v for k, v in R.UNRECORDED.items() if k != "count"}),
                         ["UNRECORDED dropped ['count'], added []"])


@needs.sources
class Recorded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = R.load_record()
        cls.quick = read(R.QUICK, cls.record)

    def test_the_record_has_every_row(self):
        from mushaf_model import sources
        self.assertEqual(set(self.record["rows"]), {f"{r}:{s}" for r in sources.RUWAT for s in range(1, 115)})
        self.assertTrue(all(len(v) == len(R.PARTS) == 3 and all(len(h) == 16 for h in v) for v in self.record["rows"].values()))

    def test_quick_matches_the_record(self):
        self.assertEqual([(b["row"], b["parts"]) for b in R.compare(self.quick, self.record)], [])

    def test_quick_reads_every_key(self):
        self.assertEqual(R.uncovered([r["keys"] for r in self.quick]), [])

    def test_a_subset_that_misses_a_key_is_caught(self):
        """A broken input: the subset without one of its rows reads a key less (some row is not redundant), and no row
        at all reads none."""
        keys = [r["keys"] for r in self.quick]
        self.assertTrue(any(R.uncovered(keys[:i] + keys[i + 1:]) for i in range(len(keys))))
        self.assertEqual(sorted(R.uncovered([])), sorted(set(R.all_keys()) - set(R.UNRECORDED)))

    def test_unrecorded_names_keys_of_keys_yaml(self):
        self.assertEqual(sorted(set(R.UNRECORDED) - set(R.all_keys())), [])
        self.assertTrue(all(R.UNRECORDED.values()))

    def test_the_quick_subset_is_small(self):
        self.assertLessEqual(len(R.QUICK), 24)
        self.assertEqual(len(set(R.QUICK)), len(R.QUICK))

    # --- broken inputs: each must fail the check where the rule or the statement is read, and nowhere else ---------------

    def test_clean_rows_pass(self):
        self.assertEqual(failing(SMALL, self.record), {})

    def test_broken_rule_silah_mim_does_nothing(self):
        """A broken input: the ṣilah of the mīm's act changes nothing; its marks go from bazzi's words (106, 44)."""
        with Patches(without_act("silah_mim")):
            res = read(SMALL, self.record)
        bad = R.compare(res, self.record)
        self.assertEqual({b["row"] for b in bad}, {"bazzi:106", "bazzi:44"})
        self.assertTrue(all("default" in b["parts"] for b in bad))
        lines = next(b for b in bad if b["row"] == "bazzi:106")["result"]["lines"]
        self.assertTrue(lines == [] or lines[0].startswith("read 106:"))   # (the words are named when build/recorded has them)

    def test_broken_rule_muttasil_does_nothing(self):
        """A broken input: the muttaṣil madd's act writes no sign; the text of the words with a madd before a hamzah moves."""
        with Patches(without_act("muttasil")):
            got = failing(SMALL, self.record)
        self.assertEqual(set(got), {"bazzi:106", "bazzi:44"})

    def test_broken_statement_munfasil_first_value(self):
        """A broken input: the statements' values of the munfaṣil read in the other order (the default is then the
        other wajh): qalun's sūrah 108 reads two values and fails in every part (its stops read the munfaṣil too); bazzi, with one value, does not."""
        from mushaf_model import statements
        real = statements.Statements.resolve

        def reversed_values(self, rawi, key, *a, **kw):
            r = real(self, rawi, key, *a, **kw)
            return dataclasses.replace(r, values=list(reversed(r.values))) if key == "munfasil" else r
        with mock.patch.object(statements.Statements, "resolve", reversed_values):
            got = failing(SMALL, self.record)
        self.assertEqual(set(got), {"qalun:108"})
        self.assertEqual(got["qalun:108"], ["default", "options", "stops"])

    def test_broken_option_changes_only_the_options_hash(self):
        """A broken input: a reading under a choice returns its first word with a letter added; the default reading is
        untouched, so only the `options` hash of the rows that have options (qalun 108, warsh 114) moves."""
        from mushaf_model import api
        real = api.Mushaf.read

        def read_with(self, rawi, ref, choice=None, stop=None, marks=False):
            ws = real(self, rawi, ref, choice=choice, stop=stop, marks=marks)
            if choice and ws:
                ws = [dataclasses.replace(ws[0], text=(ws[0].text or "") + "x"), *ws[1:]]
            return ws
        with mock.patch.object(api.Mushaf, "read", read_with):
            got = failing(SMALL, self.record)
        self.assertEqual(got, {"qalun:108": ["options"], "warsh:114": ["options"]})

    def test_broken_waqf_rule_fails_the_stops_hash_of_a_stop_form_reader_only(self):
        """A broken input: the waqf stratum derives no tashīl (waqf.derive drops them). khallad's sūrah 93 (āyahs whose stop
        form is a tashīl) moves in `stops`; warsh's 114, whose stops change no hamzah, moves in no part."""
        from mushaf_model import waqf
        real = waqf.derive

        def no_tashil(*a, **kw):
            return [d for d in real(*a, **kw) if d.takhfif != "tashil"]
        rows = [("khallad", 93), ("warsh", 114)]
        with mock.patch.object(waqf, "derive", no_tashil):
            got = failing(rows, self.record)
        self.assertIn("stops", got.get("khallad:93", []))
        self.assertNotIn("warsh:114", got)

    def test_broken_stop_of_a_madd_arid_fails_stops_only(self):
        """A broken input: a stop read (a passage that ends before the sūrah's end) returns its last word with a letter
        added. The capture's own reads (the whole sūrah, its end) are untouched, so only `stops` moves, for every rāwī."""
        from mushaf_model import api
        real = api.Mushaf.read

        def read_with(self, rawi, ref, choice=None, stop=None, marks=False):
            ws = real(self, rawi, ref, choice=choice, stop=stop, marks=marks)
            if ref.count(":") == 1 and ws and not choice and not (stop is False):
                ws = [*ws[:-1], dataclasses.replace(ws[-1], text=(ws[-1].text or "") + "x")]
            return ws
        with mock.patch.object(api.Mushaf, "read", read_with):
            got = failing([("warsh", 114), ("qalun", 108)], self.record)
        self.assertEqual(set(got), {"warsh:114", "qalun:108"})
        self.assertTrue(all("stops" in v for v in got.values()))

    def test_every_row_holds_stop_keys_where_a_form_changes_a_hamzah(self):
        by = {f"{r['rawi']}:{r['sura']}": r["keys"] for r in self.quick}
        self.assertIn("hamz_waqf_mid", by["khalaf_an_hamzah:105"])
        self.assertIn("hamz_waqf_zaid", by["khallad:108"])
        self.assertIn("hamz_waqf_final", by["hisham:14"])

    def test_diff_names_the_stop_word_and_its_waqf_label(self):
        a = {"marked": [], "at_end": [], "plain_sha": "1", "choices": {}, "candidates": {}, "switches": [],
             "stops": [{"ayah": 2, "keys": [], "words": [{"slot": "1:2:1", "text": "p"}],
                        "waqf": {"tashil": {"1:2:1": {"text": "q"}}}}]}
        b = json.loads(json.dumps(a))
        self.assertEqual(R.diff(a, b), [])
        b["stops"][0]["words"][0]["text"] = "r"
        b["stops"][0]["waqf"]["tashil"]["1:2:1"]["text"] = "s"
        self.assertEqual(R.diff(a, b), ["stop 2 1:2:1 text: p → r", "stop 2 waqf tashil 1:2:1 text: q → s"])

    def test_take_moves_a_record_of_the_older_format_only_when_its_old_hashes_hold(self):
        """A format-1 record (two hashes a row) gains the `stops` hash; an old hash that moved is refused; a partial take
        of it is refused (rows would keep two hashes under format 2)."""
        with tempfile.TemporaryDirectory() as d:
            rec, local = Path(d) / "model.json", Path(d) / "local"
            args = argparse.Namespace(rawi=["qalun"], surah="108", jobs=1, accept=False, quick=False)
            row = self.record["rows"]["qalun:108"]

            def write(rows):
                rec.write_text(json.dumps({"format": 1, "rows": rows}), encoding="utf-8")
            with mock.patch.object(R, "RECORD", rec), mock.patch.object(R, "LOCAL", local):
                write({"qalun:108": ["0" * 16, row[1]]})
                self.assertEqual(R.cmd_take(args), 1)                       # the old default hash differs: refused
                write({"qalun:108": row[:2], "warsh:114": row[:2]})
                with self.assertRaises(SystemExit):
                    R.cmd_take(args)                                        # a row left behind: refused
                write({"qalun:108": row[:2]})
                self.assertEqual(R.cmd_take(args), 0)
                self.assertEqual(R.load_record(rec)["rows"]["qalun:108"], row)

    # --- the tool itself --------------------------------------------------------------------------------------------

    def test_compare_names_a_missing_and_a_gone_row(self):
        res = [dict(r) for r in self.quick[:2]]
        rec = {"rows": {f"{r['rawi']}:{r['sura']}": r["hashes"] for r in res[:1]} | {"x:1": ["a", "b"]}}
        bad = {b["row"]: b["parts"] for b in R.compare(res, rec, full=True)}
        self.assertEqual(bad, {f"{res[1]['rawi']}:{res[1]['sura']}": ["missing"], "x:1": ["gone"]})

    def test_diff_names_the_word_and_the_field(self):
        a = {"marked": [{"slot": "1:1:1", "text": "p", "rules": []}], "at_end": [], "plain_sha": "1", "choices": {"k": {"v": []}},
             "candidates": {}, "switches": [{"choice": {"k": "v"}, "words": {"1:1:1": {"text": "q"}}}]}
        b = json.loads(json.dumps(a))
        self.assertEqual(R.diff(a, b), [])
        b["marked"][0]["text"] = "r"
        b["switches"][0]["words"]["1:1:1"]["text"] = "s"
        b["choices"]["k"] = {"w": []}
        self.assertEqual(R.diff(a, b), ["read 1:1:1 text: p → r", 'choices k: {"v":[]} → {"w":[]}',
                                        'option {"k":"v"} 1:1:1 text: q → s'])

    def test_take_does_not_overwrite_a_changed_row_unless_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            rec, local = Path(d) / "model.json", Path(d) / "local"
            args = argparse.Namespace(rawi=["qalun"], surah="108", jobs=1, accept=False, quick=False)
            with mock.patch.object(R, "RECORD", rec), mock.patch.object(R, "LOCAL", local):
                self.assertEqual(R.cmd_take(args), 0)
                good = rec.read_text(encoding="utf-8")
                self.assertEqual(R.load_record(rec)["rows"]["qalun:108"], self.record["rows"]["qalun:108"])
                rows = R.load_record(rec)["rows"]
                rows["qalun:108"] = ["0" * 16, *rows["qalun:108"][1:]]
                R.save_record(rows, rec)
                stale = rec.read_text(encoding="utf-8")
                self.assertEqual(R.cmd_take(args), 1)
                self.assertEqual(rec.read_text(encoding="utf-8"), stale)   # refused: nothing written
                args.accept = True
                self.assertEqual(R.cmd_take(args), 0)
                self.assertEqual(rec.read_text(encoding="utf-8"), good)

    def test_the_check_runs_from_the_command_line(self):
        """A fresh interpreter reads a row and agrees with the record."""
        r = subprocess.run([sys.executable, "tools/recorded.py", "check", "--rawi", "qalun", "--surah", "108", "--jobs", "1"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("1 rows read, 0 differ", r.stdout)

    def test_a_pool_reads_a_row_in_its_workers(self):
        """A pool of two reads a row in its workers (fresh interpreters): the hashes are the record's."""
        res = R.run([("qalun", 108)], 2, self.record)
        self.assertEqual([r["hashes"] for r in res], [self.record["rows"]["qalun:108"]])


if __name__ == "__main__":
    unittest.main()
