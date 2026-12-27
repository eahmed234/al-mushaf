"""tools/editor.py, the farsh editor: an edit is made in the sūrah's two files, only at its place, and only where the checks of
checks/farsh_written.py pass; a place can be given back what the last commit has; the server answers only the local page.
Edits are saved to scratch copies; every text is taken from the data (or made from it by stripping marks or doubling a
letter), never typed."""
import copy
import http.client
import json
import shutil
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from mushaf_core import farsh
from mushaf_core.paths import DATA
from tools import editor as E

SLOT = "9:36:7"  # Abū Jaʿfar's two ruwāt one group, everyone else Ḥafṣ's word (idah 270)
BOOKS, TEXTS = farsh.books(9), farsh.texts(9)
GROUP = next(g for g in TEXTS[SLOT]["groups"] if not g.get("base"))


def _bare(t: str) -> str:
    return "".join(ch for ch in t if not "\u064b" <= ch <= "\u065f" and ch != "\u06e1")


def _text(text: str, readers=None) -> dict:
    return {"at": SLOT, "text": [{"readers": readers or GROUP["readers"], "text": text}]}


def _options(slot: str = SLOT, note: str = "test") -> dict:
    n = int(slot.split(":")[0])
    return {"at": slot, "note": note, "options": E.draft(slot, farsh.books(n), farsh.texts(n))["options"]}


class Scratch(unittest.TestCase):
    """Copies of some sūrahs' files, which the editor writes; the last commit is the files as they were."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        shutil.copyfile(DATA / "labels.yaml", self.data / "labels.yaml")
        for kind in E.FILES:
            (self.data / kind).mkdir()
            for n in (2, 9):
                shutil.copyfile(farsh.path(kind, n), self.data / kind / f"{n:03d}.yaml")
        for p in (mock.patch.object(farsh, "DATA", self.data),
                  mock.patch.object(E, "committed", lambda n: (farsh.books(n, DATA), farsh.texts(n, DATA)))):
            p.start()
            self.addCleanup(p.stop)

    def lines(self, kind: str, n: int = 9) -> tuple[list[str], list[str]]:
        """(lines gone, lines new) of the scratch file against the real one."""
        import difflib
        a, b = (farsh.path(kind, n, d).read_text(encoding="utf-8").splitlines() for d in (DATA, self.data))
        d = [x for x in difflib.unified_diff(a, b, lineterm="", n=0) if x[:3] not in ("---", "+++", "@@ ") and x[:2] != "@@"]
        return [x[1:] for x in d if x[0] == "-"], [x[1:] for x in d if x[0] == "+"]


class Save(Scratch):
    def test_a_note_changes_its_place_alone(self):
        self.assertTrue(E.save(9, _options())["saved"])
        self.assertEqual((self.lines("farsh_books"), self.lines("farsh_text")), (([], []), ([], ["  note: >-", "    test"])))

    def test_a_text(self):
        r = E.preview(9, _text(_bare(GROUP["text"])))
        self.assertEqual(r["problems"], [])
        self.assertIn("letters with no mark", " ".join(r["warnings"]))   # (a bare letter passes as a sākin one)
        self.assertEqual(self.lines("farsh_text"), ([], []))             # (a preview writes nothing)
        self.assertIn("+  - text: " + _bare(GROUP["text"]), r["diff"])
        self.assertTrue(E.save(9, _text(_bare(GROUP["text"])))["saved"])
        self.assertEqual(self.lines("farsh_text"), ([f"  - text: {GROUP['text']}"], [f"  - text: {_bare(GROUP['text'])}"]))
        self.assertEqual(self.lines("farsh_books"), ([], []))

    def test_a_broken_text_is_refused_and_not_saved(self):
        t = GROUP["text"]
        for edit, says in ((_text(TEXTS[SLOT]["hafs"]), "a non-base group has the Ḥafṣ text"), (_text(t[0] + t), "changes the rasm of"),
                           (_text(t, ["ibn_jammaz"]), "no group is read by exactly ibn_jammaz"), (_text(t, ["nobody"]), "unknown name 'nobody'"),
                           (_text(t, next(g for g in TEXTS[SLOT]["groups"] if g.get("base"))["readers"]), "read Ḥafṣ's word"),
                           ({"note": "x"}, "no `at`"), ({"at": SLOT, "remove": True, **{k: v for k, v in _text(t).items() if k == "text"}}, "one of `text`")):
            r = E.save(9, edit)
            self.assertFalse(r["saved"], says)
            self.assertIn(says, " | ".join(r["problems"]))
        with self.assertRaisesRegex(ValueError, "not a word of the Ḥafṣ spine"):
            E.save(9, {**_text(t), "at": "9:36:99"})
        self.assertEqual((self.lines("farsh_books"), self.lines("farsh_text")), (([], []), ([], [])))

    def test_a_statement(self):
        """The cite of a statement: its line in data/farsh_books, and the `from` that names it."""
        e = _options(note="")
        e["options"][0]["cite"] = "idah 271"
        self.assertTrue(E.save(9, e)["saved"])
        self.assertEqual((self.lines("farsh_books")), (["    cite: idah 270"], ["    cite: idah 271"]))
        old, new = self.lines("farsh_text")
        self.assertEqual([x.replace("270", "271") for x in old], new)
        self.assertEqual(len(new), 1)

    def test_a_statement_with_a_fault_is_refused(self):
        for change, says in ((lambda o: o[0].update(cite="idah"), "cite 'idah'"), (lambda o: o[0].update(reading=""), "no `reading`"),
                             (lambda o: o[0].update(readers=["ibn_wardan"]), "no group reads for ['ibn_jammaz']"),
                             (lambda o: o[0].update(khulf=["hafs"]), "not among its readers"), (lambda o: o[0].update(text=""), "statement 1 has no text")):
            e = _options()
            change(e["options"])
            r = E.save(9, e)
            self.assertFalse(r["saved"])
            self.assertIn(says, " | ".join(r["problems"]))
        self.assertEqual((self.lines("farsh_books"), self.lines("farsh_text")), (([], []), ([], [])))

    def test_one_place_leaves_its_entry_and_is_joined_again(self):
        e = next(e for e in farsh.books(2) if len(e["place"]) > 2 and all(s in farsh.texts(2) for s in e["place"]))
        s = e["place"][1]
        edit = _options(s, farsh.texts(2)[s].get("note", ""))
        edit["options"][0]["reading"] += " (x)"
        self.assertEqual(E.save(2, edit)["problems"], [])
        now = farsh.books(2)
        self.assertEqual([x["place"] for x in now if s in x["place"]], [[s]])
        self.assertTrue(any(x["place"] == [p for p in e["place"] if p != s] and x["options"] == e["options"] for x in now))
        self.assertEqual(E.changed(2, *E.files(2)), {s})
        self.assertTrue(E.revert(2, s)["reverted"])
        self.assertEqual((self.lines("farsh_books", 2), self.lines("farsh_text", 2)), (([], []), ([], [])))

    def test_no_farsh_here_and_back(self):
        self.assertTrue(E.save(9, {"at": SLOT, "remove": True})["saved"])
        self.assertEqual((farsh.options(SLOT, farsh.books(9)), farsh.texts(9).get(SLOT)), ([], None))
        self.assertEqual(self.lines("farsh_books")[1], [])
        row = next(r for r in E.sura(9)["rows"] if r["slot"] == SLOT)   # (still listed, to be given back)
        self.assertEqual((row["changed"], row["entries"]), (True, []))
        self.assertTrue(E.revert(9, SLOT)["reverted"])
        self.assertEqual((self.lines("farsh_books"), self.lines("farsh_text")), (([], []), ([], [])))

    def test_a_new_place(self):
        s = "9:49:4"   # (idah 209 is of the noun: not farsh)
        h = E.words()[s]
        rest = [r for r in E.RUWAT if r not in GROUP["readers"]]
        r = E.save(9, {"at": s, "note": "test", "options": [
            {"readers": GROUP["readers"], "khulf": [], "reading": "x", "cite": "idah 209", "text": h + "\u064f"},
            {"readers": rest, "khulf": [], "reading": "y", "cite": "idah 209", "text": ""}]})
        self.assertEqual((r["problems"], r["saved"]), ([], True))
        self.assertEqual((self.lines("farsh_books")[0], self.lines("farsh_text")[0]), ([], []))
        self.assertEqual(farsh.texts(9)[s]["groups"][1]["text"], h)
        self.assertEqual(E.changed(9, *E.files(9)), {s})

    def test_stops(self):
        stop = {"readers": ["bazzi"], "khulf": [], "reading": "x", "cite": "wafi 301", "form": "ya_ithbat", "text": TEXTS[SLOT]["hafs"]}
        self.assertIn("no wajh of waqf_rasm", " ".join(E.save(9, {"at": SLOT, "stops": [{**stop, "form": "none"}]})["problems"]))
        self.assertTrue(E.save(9, {"at": SLOT, "stops": [stop]})["saved"])
        self.assertEqual(farsh.texts(9)[SLOT]["stops"], [stop])
        self.assertTrue(E.save(9, _options())["saved"])
        self.assertEqual(farsh.texts(9)[SLOT]["stops"], [stop])   # (an edit that says nothing of them keeps them)


class Draft(unittest.TestCase):
    def test_a_place_saved_as_it_is_does_not_change(self):
        """Every place's own statements and texts given back: the files are the same, but for a group whose `from` lacked one."""
        differ = []
        for n in range(1, 115):
            books, texts = farsh.books(n), farsh.texts(n)
            for s in texts:
                e = {"at": s, "note": texts[s].get("note", ""), "options": E.draft(s, books, texts)["options"]}
                got = E.apply(copy.deepcopy(e), books, texts)
                self.assertEqual((got[0], got[2]), (books, []), s)
                if got[1] != texts:
                    differ.append(s)
                    strip = lambda d: [{k: v for k, v in g.items() if k != "from"} for g in d["groups"]]  # noqa: E731
                    self.assertEqual(strip(got[1][s]), strip(texts[s]), s)
        self.assertEqual(differ, ["17:23:19", "17:69:13", "21:45:7", "21:67:1", "46:17:4"])

    def test_a_statement_not_all_its_readers_are_given_or_write_alike(self):
        """30:19 for Ibn Dhakwān (a way outside the ṭarīq, not offered) and 52:37 for Ḥafṣ (his ṣād has the small sīn below it):
        the statement keeps its readers, and the texts are the same after a save. Without `apart` they are not."""
        for s, r in (("30:19:14", "ibn_dhakwan"), ("52:37:7", "hafs")):
            n = int(s.split(":")[0])
            books, texts = farsh.books(n), farsh.texts(n)
            opts = E.draft(s, books, texts)["options"]
            apart = [a for o in opts for a in o.get("apart", [])]
            his = [g for g in texts[s]["groups"] if g["readers"] == [r]]
            self.assertEqual(apart, [{"readers": [r], "text": his[0]["text"], "first": [r]}] if his else [{"readers": [r], "text": ""}], s)
            save = lambda o: E.apply({"at": s, "options": copy.deepcopy(o)}, books, texts)  # noqa: B023, E731
            self.assertEqual(save(opts), (books, texts, []), s)
            self.assertNotEqual(save([{k: v for k, v in o.items() if k != "apart"} for o in opts])[1], texts, s)

    def test_first(self):
        s = "3:169:2"   # Hishām's two (wafi 240)
        books, texts = farsh.books(3), farsh.texts(3)
        his = [g for g in texts[s]["groups"] if "hisham" in g["readers"]]
        other = next(g for g in his if "hisham" not in g.get("first", []))
        got, problems = E.apply({"at": s, "first": [{"readers": ["hisham"], "text": other["text"]}]}, books, texts)[1:]
        self.assertEqual(problems, [])
        self.assertEqual([g["text"] for g in got[s]["groups"] if "hisham" in g.get("first", [])], [other["text"]])
        self.assertEqual(texts[s], farsh.texts(3)[s])   # (the files as loaded are not changed)

    def test_no_text_of_the_data_warns(self):
        """One bare letter is often right (a madd letter, an ikhfāʾ nūn), so no written text warns."""
        rows = [(s, d["hafs"], g["text"]) for s, d in farsh.all_texts().items() for g in d["groups"] if not g.get("base")]
        self.assertEqual([(s, t) for s, h, t in rows if E.unmarked(h, t)], [])
        self.assertTrue(E.unmarked(rows[0][1], _bare(rows[0][2])))

    def test_no_comparison_with_a_commit_of_another_form(self):
        old = "- place: ['9:36:7']\n  words: x\n  where: here\n  options: []\n"
        with mock.patch.object(E, "_git", lambda *a: old if a[0] == "show" else "abc\n"):
            self.assertIsNone(E.committed(9))
            self.assertEqual(E.changed(9, BOOKS, TEXTS), set())
            with self.assertRaisesRegex(ValueError, "another form"):
                E.revert(9, SLOT)
        E._at_commit.cache_clear()


class Server(unittest.TestCase):
    """The server answers the page on 127.0.0.1 or localhost only: another site's page (Origin) or a rebinding name
    (Host) is refused, and a POST must be JSON (a plain form can't send it without the browser asking first)."""

    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), E.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def ask(self, method: str, path: str, headers: dict, body: bytes | None = None) -> int:
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest(method, path, skip_host=True)
        for k, v in headers.items():
            c.putheader(k, v)
        c.putheader("Content-Length", str(len(body or b"")))
        c.endheaders(body)
        r = c.getresponse()
        r.read()
        c.close()
        return r.status

    def test_host(self):
        self.assertEqual(self.ask("GET", "/", {"Host": f"127.0.0.1:{self.port}"}), 200)
        self.assertEqual(self.ask("GET", "/", {"Host": f"localhost:{self.port}"}), 200)
        self.assertEqual(self.ask("GET", "/", {"Host": "evil.example"}), 403)
        self.assertEqual(self.ask("GET", "/", {"Host": f"evil.example:{self.port}"}), 403)

    def test_post(self):
        here = {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"}
        body = json.dumps({"n": 9, "edit": {}}).encode()
        self.assertEqual(self.ask("POST", "/api/preview", here, body), 200)
        self.assertEqual(self.ask("POST", "/api/preview", {**here, "Origin": f"http://127.0.0.1:{self.port}"}, body), 200)
        self.assertEqual(self.ask("POST", "/api/preview", {**here, "Origin": "http://evil.example"}, body), 403)
        self.assertEqual(self.ask("POST", "/api/preview", {**here, "Content-Type": "text/plain"}, body), 403)


if __name__ == "__main__":
    unittest.main()
