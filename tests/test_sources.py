"""The sources are the pinned ones, and the spine is what tools/build_spine.py makes from them."""
import contextlib
import csv
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mushaf_core import spine
from mushaf_core.paths import ROOT, SOURCES
from tools import build_spine, fetch_sources

from . import needs


def mismatched(rows, base) -> list[str]:
    """The paths of `rows` (tools/sources.tsv) whose file under `base` is missing or has another sha256 (the check
    test_checksums makes of sources/)."""
    return [r["path"] for r in rows if not (base / r["path"]).exists() or fetch_sources.sha(base / r["path"]) != r["sha256"]]


@needs.sources
class Sources(unittest.TestCase):
    def rows(self):
        with open(ROOT / "tools" / "sources.tsv", encoding="utf-8") as f:
            return list(csv.DictReader(f, delimiter="\t"))

    def smallest(self):
        return min(self.rows(), key=lambda r: (SOURCES / r["path"]).stat().st_size)

    def test_checksums(self):
        self.assertEqual(mismatched(self.rows(), SOURCES), [])

    def test_planted_tampered_file_is_caught(self):
        """A broken input to the check itself: a copy of sources/ with one byte of one file flipped, a file gone, and a
        row's sha256 changed; each is named by the check that passes sources/ itself."""
        rows = sorted(self.rows(), key=lambda r: (SOURCES / r["path"]).stat().st_size)[:2]
        row = rows[0]
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for r in rows:
                (base / r["path"]).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SOURCES / r["path"], base / r["path"])
            self.assertEqual(mismatched(rows, base), [])
            data = bytearray((base / row["path"]).read_bytes())
            data[len(data) // 2] ^= 1
            (base / row["path"]).write_bytes(data)
            self.assertEqual(mismatched(rows, base), [row["path"]])
            (base / rows[1]["path"]).unlink()
            self.assertEqual(mismatched(rows, base), [row["path"], rows[1]["path"]])
            self.assertEqual(mismatched([{**rows[0], "sha256": "0" * 64}], SOURCES), [rows[0]["path"]])

    def fetch(self, row, dest_bytes, curl_bytes=None, src=None, curl_exit=0):
        """fetch_sources.main over a tools/sources.tsv of this one row, with sources/ and the fetch's root under a scratch
        directory: `dest_bytes` is the file already there (None: none), `curl_bytes` what a download writes, `src` the
        directory `--from` names, `curl_exit` curl's exit status where the download fails. Returns (exit status or the line it
        stopped with, what it printed, the file afterwards)."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "tools").mkdir()
            cols = ["id", "path", "url", "sha256", "licence"]
            with open(root / "tools" / "sources.tsv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, cols, delimiter="\t", extrasaction="ignore")
                w.writeheader()
                w.writerow(row)
            out = root / "sources" / row["path"]
            if dest_bytes is not None:
                out.parent.mkdir(parents=True)
                out.write_bytes(dest_bytes)

            def curl(cmd, check):
                if curl_exit:
                    raise subprocess.CalledProcessError(curl_exit, cmd)
                Path(cmd[cmd.index("-o") + 1]).write_bytes(curl_bytes)
            argv = ["fetch_sources.py"] + (["--from", str(src)] if src else [])
            buf, code = io.StringIO(), 0
            with mock.patch.object(fetch_sources, "ROOT", root), mock.patch.object(fetch_sources, "DEST", root / "sources"), \
                    mock.patch.object(fetch_sources.subprocess, "run", curl), mock.patch("sys.argv", argv), \
                    contextlib.redirect_stdout(buf):
                try:
                    fetch_sources.main()
                except SystemExit as e:
                    code = e.code
            return code, buf.getvalue(), out.read_bytes() if out.exists() else None

    def test_fetch_replaces_a_tampered_file_and_flags_a_bad_download(self):
        """The fetch's own check: a file under sources/ with the wrong sha256 is not kept (it is fetched again), and a
        download that does not match the row exits 1 with BAD. Broken inputs: a tampered file, a tampered download."""
        row = self.smallest()
        good = (SOURCES / row["path"]).read_bytes()
        bad = bytes([good[0] ^ 1]) + good[1:]
        # the right file there: kept, nothing fetched
        code, out, got = self.fetch(row, good, curl_bytes=bad)
        self.assertEqual((code, out, got == good), (0, "", True))
        # a tampered file there and the right one under --from: copied over it
        with tempfile.TemporaryDirectory() as src:
            (Path(src) / row["path"]).parent.mkdir(parents=True)
            (Path(src) / row["path"]).write_bytes(good)
            code, out, got = self.fetch(row, bad, src=src)
        self.assertEqual((code, out, got == good), (0, f"ok  copied     {row['path']}\n", True))
        # a tampered file there and a download that is tampered too: BAD, exit 1
        code, out, got = self.fetch(row, bad, curl_bytes=bad)
        self.assertEqual((code, out), (1, f"BAD downloaded {row['path']}\n"))

    def test_a_download_that_fails_names_the_file_and_leaves_none(self):
        """A download curl could not make (a host that limits requests answers 429, curl's exit 22): the fetch stops with the
        file's name and its address, not a traceback, and leaves no file behind. Broken input: curl's exit status 22."""
        row = self.smallest()
        code, out, got = self.fetch(row, None, curl_exit=22)
        self.assertEqual((out, got), ("", None))
        for part in (row["path"], row["url"], "curl exit 22"):
            self.assertIn(part, code)


@needs.sources
class Spine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = build_spine.build()

    def differing(self, items):
        on_disk = list(spine.items())
        return [a["id"] for a, b in zip(items, on_disk) if a != b] + (["length"] if len(items) != len(on_disk) else [])

    def test_counts(self):
        kinds = {}
        for it in spine.items():
            kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
        self.assertEqual(kinds, {"word": 77430, "ayah_end": 6236, "hizb": 199})

    def test_spine_is_built_from_the_pinned_text(self):
        self.assertEqual(self.differing(self.built), [])

    def test_planted_changed_word_is_caught(self):
        items = json.loads(json.dumps(self.built))
        w = next(i for i in items if i["id"] == "2:2:1")
        w["clusters"] = w["clusters"][:-1]
        self.assertEqual(self.differing(items), ["2:2:1"])
