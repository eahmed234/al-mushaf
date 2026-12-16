"""tools/editor.py, the farsh editor: what it saves is what the edits file's rules and the writers' checks accept, a save
and a removal leave the file's other edits and comments as they were, a place whose edit was taken out shows as not
built, and the server answers only the local page. Edits are written to scratch copies; every text is taken from
today's data (or made from it by stripping marks or doubling a letter), never typed."""
import http.client
import json
import shutil
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from mushaf_core import yamlio
from mushaf_core.paths import DATA
from pipeline import farsh_edits as FE
from tools import editor as E

from . import needs

SLOT = "9:36:7"  # Abū Jaʿfar's two ruwāt one group, everyone else Ḥafṣ's word (idah 270); no edit there today


def _text() -> dict:
    return yamlio.safe_load((DATA / "farsh_text" / "009.yaml").read_text(encoding="utf-8"))[SLOT]


def _group() -> dict:
    return next(g for g in _text()["groups"] if "hafs" not in g["readers"])


def _edit(text: str, readers: list | None = None) -> dict:
    return {"at": SLOT, "note": "test", "text": {" ".join(readers or _group()["readers"]): text}}


def _bare(t: str) -> str:
    return "".join(ch for ch in t if not "ً" <= ch <= "ٟ" and ch != "ۡ")


class Scratch(unittest.TestCase):
    """The edits files in a scratch folder, starting as today's."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "farsh_edits"
        shutil.copytree(FE.DIR, self.dir)
        self.file = self.dir / "009.yaml"
        self.before = self.file.read_text(encoding="utf-8")
        p = mock.patch.object(FE, "DIR", self.dir)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)


@needs.sources
class File(Scratch):
    def test_put_then_drop_gives_the_file_back(self):
        y = FE.block(_edit(_group()["text"]))
        t = FE.put(self.before, 9, y, [SLOT])
        self.assertIn(y, t)
        self.assertEqual(FE.drop(t, SLOT), self.before)

    def test_put_replaces_and_keeps_the_comment(self):
        self.assertEqual(len(FE.load(9)[0]), 2)   # (pinned 2026-12-14: the two edits data/farsh_edits/009.yaml holds today)
        old = FE.load(9)[0][0]
        rs, text = old["text"][0]
        t = FE.put(self.before, 9, FE.block({"at": old["at"][0], "note": "changed", "text": {" ".join(rs): text}}),
                   old["at"])
        self.assertEqual(t.count(f"'{old['at'][0]}'"), 1)
        comment = next(ln for ln in self.before.splitlines() if ln.startswith("# ") and "commit" in ln)
        self.assertIn(comment + "\n- at: '" + old["at"][0], t)
        self.assertIn("note: changed", t)

    def test_drop_the_last_edit(self):
        t = self.before
        edits = FE.load(9)[0]
        self.assertEqual(len(edits), 2)   # (pinned 2026-12-14: so the loop below drops two, and the second is the last)
        for i, e in enumerate(edits):
            t = FE.drop(t, e["at"][0])
            self.assertEqual(t == "", i == len(edits) - 1, e["at"])
        self.assertEqual(t, "")

    def test_saved_block_loads_back(self):
        self.file.write_text(FE.put(self.before, 9, FE.block(_edit(_group()["text"])), [SLOT]), encoding="utf-8")
        eds, probs = FE.load(9)
        self.assertEqual(probs, [])
        e = next(e for e in eds if SLOT in e["at"])
        self.assertEqual(e["text"], [(_group()["readers"], _group()["text"])])


@needs.sources
class Preview(Scratch):
    def test_todays_text_passes(self):
        v = E.preview(9, _edit(_group()["text"]))
        self.assertEqual((v["problems"], v["deep"], v["warnings"]), ([], [], []))

    def test_broken_texts_are_refused(self):
        hafs, t = _text()["hafs"], _group()["text"]
        def deep(edit):
            return " | ".join(E.preview(9, edit)["deep"])
        # Ḥafṣ's word given to a group the books part from him
        self.assertIn("a non-base group has the Ḥafṣ text", deep(_edit(hafs)))
        # a letter added: the rasm breaks
        self.assertIn("changes the rasm of", deep(_edit(t[0] + t)))
        # one rāwī of a group alone
        self.assertIn("no group is read by exactly ibn_jammaz", deep(_edit(t, ["ibn_jammaz"])))

    def test_bare_text_warns(self):
        """A word typed without its marks passes the writers' check (a bare letter reads as sākin): the editor warns."""
        v = E.preview(9, _edit(_bare(_group()["text"])))
        self.assertEqual((v["problems"], v["deep"]), ([], []))
        self.assertIn("letters with no mark", " ".join(v["warnings"]))

    def test_no_written_text_warns(self):
        """One bare letter is often right (a madd letter, an ikhfāʾ nūn), so no text written today warns."""
        groups = [(k, c["hafs"], g["text"]) for f in sorted((DATA / "farsh_text").glob("*.yaml"))
                  for k, c in (yamlio.safe_load(f.read_text(encoding="utf-8")) or {}).items() if isinstance(c, dict)
                  for g in c.get("groups") or [] if g.get("text") and "hafs" not in g["readers"]]
        self.assertGreater(len(groups), 0)   # (the loop below ran over something: 2,916 groups on 2026-12-14)
        self.assertEqual([(k, t) for k, h, t in groups if E.unmarked(h, t)], [])
        k, h, t = groups[0]
        self.assertTrue(E.unmarked(h, _bare(t)), "a text stripped of its marks is what `unmarked` names")   # (the twin)

    def test_no_slot(self):
        self.assertEqual(E.preview(9, {"note": "x"})["problems"], ["no `at`: which word?"])

    def test_save_refuses_a_broken_edit_and_delete_restores(self):
        r = E.save(9, _edit(_text()["hafs"]))
        self.assertFalse(r["saved"])
        self.assertEqual(self.file.read_text(encoding="utf-8"), self.before)
        r = E.save(9, _edit(_group()["text"]))
        self.assertTrue(r["saved"])
        self.assertIn(f"'{SLOT}'", self.file.read_text(encoding="utf-8"))
        E.delete(9, SLOT)
        self.assertEqual(self.file.read_text(encoding="utf-8"), self.before)


@needs.sources
class Leftovers(Scratch):
    """A place the built files still give an edit that the edits file no longer has: not built (Apply undoes it)."""

    def setUp(self):
        super().setUp()
        self.data = Path(self.tmp.name) / "data"
        (self.data / "farsh_books").mkdir(parents=True)
        p = mock.patch.object(E, "DATA", self.data)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(E.REMOVED.clear)
        self.addCleanup(E.JOBS.jobs.pop, "apply-9", None)
        self.books = (DATA / "farsh_books" / "009.yaml").read_text(encoding="utf-8")
        (self.data / "farsh_books" / "009.yaml").write_text(self.books, encoding="utf-8")
        self.eds = FE.load(9)[0]
        self.texts = FE._book_files(9)[1]

    def test_todays_files_have_none(self):
        self.assertEqual(E.leftovers(9, self.texts, self.eds), set())

    def test_an_edited_text(self):
        texts = {**self.texts, SLOT: {**self.texts[SLOT], "status": "edited"}}
        self.assertEqual(E.leftovers(9, texts, self.eds), {SLOT})

    def test_an_edited_entry(self):
        lines = self.books.splitlines(keepends=True)
        i = next(i for i, ln in enumerate(lines) if ln.startswith("- place:") and SLOT in "".join(lines[i:i + 3]))
        lines.insert(i, "# edited in data/farsh_edits/009.yaml\n")
        (self.data / "farsh_books" / "009.yaml").write_text("".join(lines), encoding="utf-8")
        self.assertEqual(E.leftovers(9, self.texts, self.eds), {SLOT})

    def test_a_removal_taken_out(self):
        self.file.write_text(self.before + FE.block({"at": SLOT, "remove": True, "cite": "idah 270", "note": "test"}),
                             encoding="utf-8")
        self.assertEqual(FE.load(9)[1], [])
        E.delete(9, SLOT)
        self.assertEqual(E.leftovers(9, self.texts, self.eds), {SLOT})
        E.JOBS.jobs["apply-9"] = {"running": False, "code": 1, "started": time.time() + 1}
        self.assertEqual(E.leftovers(9, self.texts, self.eds), {SLOT}, "a failed Apply leaves it")
        E.JOBS.jobs["apply-9"] = {"running": False, "code": 0, "started": time.time() + 1}
        self.assertEqual(E.leftovers(9, self.texts, self.eds), set())


@needs.sources
class Cases(unittest.TestCase):
    def test_todays_texts_pass_the_check_before_a_build(self):
        """case_at and case_groups (pipeline/farsh_text) make the writers' check of one slot from the built files."""
        from pipeline import farsh_text as FT
        books, texts = FE._book_files(9)
        bad, ran = {}, 0
        for s, d in texts.items():
            c = FT.case_at(s, books)
            if c is not None and isinstance(d, dict) and d.get("groups"):
                ran += 1
                bad.update({s: m for m in FT.check(c, FT.case_groups(c, d))})
        self.assertGreater(ran, 0)   # (76 slots of sūrah 9 on 2026-12-14)
        self.assertEqual(bad, {})
        # a broken input: a group with no text is named by the same check
        s0 = next(s for s, d in texts.items() if FT.case_at(s, books) is not None and isinstance(d, dict) and d.get("groups"))
        c0 = FT.case_at(s0, books)
        broken = FT.case_groups(c0, {**texts[s0], "groups": [{**g, "text": None} for g in texts[s0]["groups"]]})
        self.assertTrue(any("no text" in m for m in FT.check(c0, broken)))
        self.assertIsNone(FT.case_at("9:1:1", books))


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
