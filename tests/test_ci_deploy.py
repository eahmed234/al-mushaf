"""The CI workflow publishes the site only when every check passed, and publishes what `site` built (docs/deploy.md)."""
import copy
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from mushaf_core import yamlio
from mushaf_core.paths import ROOT
from tools.ship import PAGES_ENV

WORKFLOW = ROOT / ".github/workflows/ci.yml"
CHECKS = {"tests", "site", "web"}
# the proofs `site` keeps, one a page layout
PROOFS = {"build/pack/proof.json", "build/indopak13/pack/proof.json", "build/indopak16/pack/proof.json", "build/indopak15/pack/proof.json"}
# the commands of each job that checks, each a line of its own: nothing narrows it and nothing hides that it failed
RUNS = {
    "tests": ("cargo test --release --locked --manifest-path engine/Cargo.toml", "./mushaf check",
              "./mushaf record check --audit", "python tools/test.py -j 4 --strict", "python -m checks.ledger", "python -m checks.api --all"),
    "site": ("cargo fetch --locked --manifest-path engine/Cargo.toml", "./mushaf build", "python -m render.shapes", "python tools/test.py test_madd_data", "python -m render.shawahid_data build",
             "python -m checks.shawahid_pages", "python -m render.reconciled_data build", "npm run assets", "npm run typecheck", "npm run bundle", "tar -I 'zstd -1 -T0' -cf built.tar.zst build web/public"),
    "web": ("tar -I zstd -xf built.tar.zst", "npm test -- --part ${{ matrix.part }}/6"),
}
# the site is made of what `npm run assets` published, which is what the `web` jobs are given to check
ORDER = {"site": ("npm run assets", "npm run bundle", "tar -I 'zstd -1 -T0' -cf built.tar.zst build web/public"),
         "web": ("tar -I zstd -xf built.tar.zst", "npm test -- --part ${{ matrix.part }}/6")}


def lines(job: dict) -> list[str]:
    return [ln.strip() for s in job.get("steps", []) for ln in str(s.get("run", "")).split("\n")]


def uploads(job: dict) -> list[str]:
    ups = [s for s in job.get("steps", []) if "upload-artifact" in str(s.get("uses", ""))]
    return [str(s.get("with", {}).get("name")) for s in ups]


def secrets_and_rights(ci: dict) -> list[str]:
    """Who holds the Cloudflare secrets and who may write to the repository: [] when each has no more than it needs."""
    jobs, out = ci["jobs"], []
    deploy, tag = jobs.get("deploy", {}), jobs.get("tag", {})
    secret = ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")
    publish = [s for s in deploy.get("steps", []) if "pages deploy" in str(s.get("run", ""))]
    if len(publish) != 1 or any(publish[0].get("env", {}).get(n) != f"${{{{ secrets.{n} }}}}" for n in secret):
        out.append("the step that publishes does not read the Cloudflare secrets")
    # elsewhere a secret is only compared with '', which gives true or false
    rest = {**deploy, "steps": [s for s in deploy.get("steps", []) if s not in publish]}
    if "secrets." in re.sub(r"secrets\.\w+ != ''", "", str(rest)):
        out.append("a Cloudflare secret is given to more than the step that publishes")
    if "CLOUDFLARE" in str(ci.get("env", {})) or any("secrets." in str(j.get("env", {})) for j in jobs.values()):
        out.append("a secret is in a whole job's or the workflow's environment")
    if ci.get("permissions") != {"contents": "read"}:
        out.append(f"the workflow's permissions are not contents: read: {ci.get('permissions')}")
    out += [f"`{name}` may write: {j['permissions']}" for name, j in jobs.items()
            if name != "tag" and "write" in str(j.get("permissions", ""))]
    if tag.get("permissions") != {"contents": "write"} or "secrets." in str(tag):
        out.append("`tag` must have contents: write and no secret")
    if tag.get("needs") != "deploy" or any(f in str(tag.get("if", "")) for f in ("always(", "failure(", "cancelled(", "||")):
        out.append("`tag` must run only after `deploy` passed")
    for name, job in jobs.items():
        for s in job.get("steps", []):
            uses = str(s.get("uses", ""))
            if name != "tag" and uses.startswith("actions/checkout@") and s.get("with", {}).get("persist-credentials") is not False:
                out.append(f"`{name}` keeps the token in its checkout")
    return out


def unpinned(flow: dict) -> list[str]:
    """The actions of a workflow that are not named by a full commit."""
    return [u for j in flow["jobs"].values() for s in j.get("steps", []) if (u := str(s.get("uses", "")))
            and not re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u)]


def leaves_pages(flow: dict) -> list[str]:
    """Where a workflow would leave pages undrawn: it names ship's switch (an environment, a command, $GITHUB_ENV), or runs
    ship itself, which sets it. [] for CI, which is where those pages are left to."""
    said = json.dumps({k: v for k, v in flow.items() if k is not True}, default=str)   # (YAML reads a bare `on` as True)
    return [f"the workflow has `{word}`: CI would leave pages undrawn" for word in (PAGES_ENV, "tools/ship.py") if word in said]


def problems(ci: dict) -> list[str]:
    """What is wrong with the workflow's deploy gate: [] when it is right."""
    jobs, out = ci["jobs"], []
    deploy = jobs.get("deploy", {})
    if set(deploy.get("needs", [])) != CHECKS:
        out.append(f"deploy must need exactly {sorted(CHECKS)}: {deploy.get('needs')}")
    cond = str(deploy.get("if", ""))
    if "refs/heads/main" not in cond or "'push'" not in cond:
        out.append(f"deploy must run only on a push to main: {cond!r}")
    if any(f in cond for f in ("always(", "failure(", "cancelled(", "||")):
        out.append(f"deploy must not run where a job it needs failed: {cond!r}")
    steps = [str(s.get("run", "")) + str(s.get("uses", "")) for s in deploy.get("steps", [])]
    published = [i for i, s in enumerate(steps) if "wrangler" in s and "pages deploy" in s]
    if not published:
        out.append("deploy does not run wrangler pages deploy")
    elif "tools/deploy/node_modules/.bin/wrangler " not in steps[published[0]] or not any(
            s.get("run") == "npm ci" and s.get("working-directory") == "tools/deploy" for s in deploy.get("steps", [])):
        out.append("deploy does not publish with the wrangler of tools/deploy's lockfile")
    # the index is numbered before it is published, and the number is tagged (by the job that follows) after it is seen live
    at = [i for i, s in enumerate(steps) if "readings_version.ts" in s] + published + [i for i, s in enumerate(steps) if "cmp -s live.json" in s]
    if len(at) != 3 or at != sorted(at):
        out.append("deploy does not number the readings, publish them and see them live, in this order")
    tag = jobs.get("tag", {})
    if not any("git tag -a" in ln for ln in lines(tag)) or deploy.get("outputs", {}).get("tag") != "${{ steps.version.outputs.tag }}" \
            or "needs.deploy.outputs.tag" not in str(tag.get("if", "")):
        out.append("the number `deploy` gave is not tagged")
    out += secrets_and_rights(ci)
    out += leaves_pages(ci)
    if not any("download-artifact" in s for s in steps):
        out.append("deploy does not publish the artifact of `site`")

    for name, needed in RUNS.items():
        job = jobs.get(name, {})
        run = lines(job)
        out += [f"`{name}` does not run {n}" for n in needed if n not in run]
        at = [run.index(n) for n in ORDER.get(name, ()) if n in run]
        if at != sorted(at):
            out.append(f"`{name}` does not run these in this order: {ORDER[name]}")
        if any("if" in x or "continue-on-error" in x for x in [job, *job.get("steps", [])]):
            out.append(f"`{name}` has a job or a step that may be skipped or may fail")
    # the parts of web's tests are all of them, and read what `site` built
    web = jobs.get("web", {})
    parts = [m[1] for ln in lines(web) if (m := re.search(r"--part \$\{\{ matrix\.part \}\}/(\d+)$", ln))]
    if len(parts) != 1 or web.get("strategy", {}).get("matrix") != {"part": list(range(1, int(parts[0]) + 1))}:
        out.append(f"`web` does not run every part: {web.get('strategy')} of {parts}")
    if "built" not in uploads(jobs.get("site", {})) or web.get("needs") != "site" or not any(
            "download-artifact" in str(s.get("uses", "")) and s.get("with", {}).get("name") == "built" for s in web.get("steps", [])):
        out.append("`web` does not check what `site` built")
    out += [f"`{name}` reads a secret" for name, job in jobs.items() if name != "deploy" and "secrets." in str(job)]
    if "site" not in uploads(jobs.get("site", {})):
        out.append("`site` does not upload the artifact `site`")
    proofs = {ln.strip() for s in jobs.get("site", {}).get("steps", []) if s.get("with", {}).get("name") == "proof"
              for ln in str(s["with"].get("path", "")).split("\n")}
    if not PROOFS <= proofs:
        out.append(f"`site` does not upload the proofs {sorted(PROOFS - proofs)}")
    return out


def ignored_but_read(on: dict, root) -> list[str]:
    """The `paths-ignore` patterns of the push trigger that match a file a build or a test reads: the code, the data, the
    tests and the web (every tracked file but a document)."""
    import fnmatch
    import subprocess
    files = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split("\n")
    documents = ("docs/", "mobile/", ".claude/")
    out = []
    for pat in on["push"].get("paths-ignore", []):
        rx = pat.replace("**/", "\0").replace("**", "*")   # (`**` as fnmatch's `*`, which crosses `/`)
        hit = [f for f in files if fnmatch.fnmatch(f, rx.replace("\0", "*")) and not (
            f.endswith(".md") and (f.startswith(documents) or f in ("README.md", "STATUS.md")))]
        if hit:
            out.append(pat)
    return out


def rerun(job: str, old: str, new: str):
    """An edit of a workflow: the job's command line `old` replaced by `new`."""
    def edit(c):
        hit = [s for s in c["jobs"][job]["steps"] if old in str(s.get("run", "")).split("\n")]
        assert hit, (job, old)
        for s in hit:
            s["run"] = "\n".join(new if ln == old else ln for ln in s["run"].split("\n"))
    return edit


def swap(job: str, a: str, b: str):
    """An edit of a workflow: two of the job's command lines in each other's place."""
    def edit(c):
        for old, new in ((a, "\0"), (b, a), ("\0", b)):
            rerun(job, old, new)(c)
    return edit


def step(job: str, **change):
    return lambda c: c["jobs"][job]["steps"][-1].update(change)


class DeployGate(unittest.TestCase):
    def setUp(self):
        self.ci = yamlio.safe_load(WORKFLOW.read_text(encoding="utf-8"))

    def test_the_workflow_as_it_is(self):
        self.assertEqual(problems(self.ci), [])

    def test_broken_workflows_are_caught(self):
        broken_ones = {
            "a deploy that does not wait for the site": lambda c: c["jobs"]["deploy"]["needs"].remove("site"),
            "a deploy that does not wait for the tests": lambda c: c["jobs"]["deploy"]["needs"].remove("tests"),
            "a deploy on every branch": lambda c: c["jobs"]["deploy"].pop("if"),
            "a deploy after a failure": lambda c: c["jobs"]["deploy"].update(
                {"if": "always() && github.event_name == 'push' && github.ref == 'refs/heads/main'"}),
            "a record read in part": rerun("tests", "./mushaf record check --audit", "./mushaf record check --audit --surah 1"),
            "a record that is not checked": rerun("tests", "./mushaf record check --audit", "true"),
            "a record checked without the audit": rerun("tests", "./mushaf record check --audit", "./mushaf record check"),
            "a test run whose failure is hidden": rerun("tests", "python tools/test.py -j 4 --strict",
                                                        "python tools/test.py -j 4 --strict || true"),
            "tests that let skips pass": rerun("tests", "python tools/test.py -j 4 --strict",
                                               "python tools/test.py -j 4"),
            "a build of some ruwāt": rerun("site", "./mushaf build", "./mushaf build hafs"),
            "rulings whose verses are not checked": rerun("site", "python -m render.shawahid_data build",
                                                          "python -m render.shawahid_data build || true"),
            "a site published from part of the build": rerun("site", "npm run assets", "npm run assets -- --partial"),
            "a site bundled before its files are published": swap("site", "npm run assets", "npm run bundle"),
            "a deploy that does not wait for the web tests": lambda c: c["jobs"]["deploy"]["needs"].remove("web"),
            "a part of the web tests left out": lambda c: c["jobs"]["web"]["strategy"]["matrix"]["part"].pop(),
            "a part of the web tests excluded": lambda c: c["jobs"]["web"]["strategy"]["matrix"].update(exclude=[{"part": 2}]),
            "more parts than are run": rerun("web", "npm test -- --part ${{ matrix.part }}/6", "npm test -- --part ${{ matrix.part }}/7"),
            "web tests of another build": lambda c: next(s for s in c["jobs"]["web"]["steps"] if "download-artifact" in str(s.get("uses", "")))[
                "with"].update(name="site"),
            "web tests before there is a build": swap("web", "tar -I zstd -xf built.tar.zst", "npm test -- --part ${{ matrix.part }}/6"),
            "a step that may fail": step("tests", **{"continue-on-error": True}),
            "a step that may be skipped": step("tests", **{"if": "false"}),
            "a job that may fail": lambda c: c["jobs"]["site"].update({"continue-on-error": True}),
            "a secret outside deploy": step("tests", env={"T": "${{ secrets.CLOUDFLARE_API_TOKEN }}"}),
            "readings published with no version": lambda c: c["jobs"]["deploy"]["steps"].pop(
                next(i for i, s in enumerate(c["jobs"]["deploy"]["steps"]) if s.get("id") == "version")),
            "readings numbered after they are published": lambda c: c["jobs"]["deploy"]["steps"].append(c["jobs"]["deploy"]["steps"].pop(
                next(i for i, s in enumerate(c["jobs"]["deploy"]["steps"]) if s.get("id") == "version"))),
            "readings tagged before they are live": lambda c: c["jobs"]["tag"].update(needs="site"),
            "a tag after a failed deploy": lambda c: c["jobs"]["tag"].update({"if": "always() && needs.deploy.outputs.tag != ''"}),
            "readings never tagged": lambda c: c["jobs"].pop("tag"),
            "a number that does not reach the tag": lambda c: c["jobs"]["deploy"].pop("outputs"),
            "the token in the whole job": lambda c: c["jobs"]["deploy"]["env"].update(T="${{ secrets.CLOUDFLARE_API_TOKEN }}"),
            "the token in another step": step("deploy", env={"T": "${{ secrets.CLOUDFLARE_API_TOKEN }}"}),
            "a deploy job that may write": lambda c: c["jobs"]["deploy"]["permissions"].update(contents="write"),
            "a workflow that may write": lambda c: c["permissions"].update(contents="write"),
            "a secret in the job that writes": step("tag", env={"T": "${{ secrets.CLOUDFLARE_API_TOKEN }}"}),
            "a checkout that keeps the token": lambda c: c["jobs"]["site"]["steps"][0]["with"].pop("persist-credentials"),
            "wrangler resolved afresh": lambda c: next(s for s in c["jobs"]["deploy"]["steps"] if "pages deploy" in s.get("run", "")).update(
                run="npx --yes wrangler@4.176.0 pages deploy site"),
            "a site whose artifact is not uploaded": lambda c: c["jobs"]["site"]["steps"].pop(
                next(i for i, s in enumerate(c["jobs"]["site"]["steps"])
                     if "upload-artifact" in str(s.get("uses", "")) and s["with"]["name"] == "site")),
            "one layout's proof alone": lambda c: next(s for s in c["jobs"]["site"]["steps"]
                if s.get("with", {}).get("name") == "proof")["with"].update(path="build/pack/proof.json"),
        }
        broken_ones.update({f"{job} without {cmd}": rerun(job, cmd, "true")
                            for job, cmds in RUNS.items() for cmd in cmds})
        for what, edit in broken_ones.items():
            with self.subTest(what):
                broken = copy.deepcopy(self.ci)
                edit(broken)
                self.assertTrue(problems(broken), what)

    def test_no_workflow_leaves_pages_undrawn(self):
        for f in sorted((ROOT / ".github/workflows").glob("*.yml")):
            self.assertEqual(leaves_pages(yamlio.safe_load(f.read_text(encoding="utf-8"))), [], f.name)
        for what, edit in {
            "in the workflow's environment": lambda c: c.update(env={PAGES_ENV: "cached"}),
            "in a job's environment": lambda c: c["jobs"]["web"].update(env={PAGES_ENV: "cached"}),
            "in a step's environment": step("web", env={PAGES_ENV: "cached"}),
            "set for the steps that follow": lambda c: c["jobs"]["web"]["steps"].insert(0, {"run": f'echo "{PAGES_ENV}=cached" >> "$GITHUB_ENV"'}),
            "ship run in its place": lambda c: c["jobs"]["web"]["steps"].append({"run": "python tools/ship.py --site"}),
        }.items():
            with self.subTest(what):
                broken = copy.deepcopy(self.ci)
                edit(broken)
                self.assertEqual(len(problems(broken)), 1, problems(broken))
                self.assertIn("leave pages undrawn", problems(broken)[0])

    def test_every_action_is_pinned_to_a_commit(self):
        for f in sorted((ROOT / ".github/workflows").glob("*.yml")):
            self.assertEqual(unpinned(yamlio.safe_load(f.read_text(encoding="utf-8"))), [], f.name)
        for bad in ("actions/checkout@v4", "actions/checkout@3d3c42e", "actions/checkout@main"):
            self.assertEqual(unpinned({"jobs": {"a": {"steps": [{"uses": bad}]}}}), [bad])

    def test_a_push_of_documents_only_runs_nothing_and_a_pull_request_everything(self):
        on = self.ci.get("on", self.ci.get(True))   # (YAML reads a bare `on` as True)
        self.assertEqual(ignored_but_read(on, ROOT), [])
        self.assertIsNone((on["pull_request"] or {}).get("paths-ignore"))
        self.assertIn("docs/**", on["push"]["paths-ignore"])
        # the broken inputs: a list that would skip a file the build reads, and a filter on the pull request
        bad = copy.deepcopy(on)
        bad["push"]["paths-ignore"] += ["engine/**", "tests/**"]
        self.assertEqual(sorted(ignored_but_read(bad, ROOT)), ["engine/**", "tests/**"])


    def tip_step(self) -> dict:
        return next(s for s in self.ci["jobs"]["deploy"]["steps"] if s.get("id") == "tip")

    def test_the_documents_of_the_deploy_are_those_that_run_nothing(self):
        on = self.ci.get("on", self.ci.get(True))
        files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
        files += ["docs/a/b.md", "mobile/a/b.md", "a/docs/b.md", "xREADME.md", "READMEXmd", ".claude/other.md"]

        def ignored(f: str) -> bool:   # as GitHub reads the list: `**` crosses a `/`, `*` does not
            return any(re.fullmatch(".*".join("[^/]*".join(map(re.escape, p.split("*"))) for p in pat.split("**")), f)
                       for pat in on["push"]["paths-ignore"])
        differ = lambda rx: [f for f in files if f and bool(re.search(rx, f)) != ignored(f)]
        documents = self.tip_step()["env"]["DOCUMENTS"]
        self.assertEqual(differ(documents), [])
        self.assertIn("mobile/a/b.md", differ(documents.replace("[^/]*", ".*")))
        self.assertIn("STATUS.md", differ(documents.replace("|STATUS\\.md", "")))

    def test_a_run_publishes_when_main_moved_on_by_documents_alone(self):
        """The step itself, with `git` and `gh` that say where main is and what changed since."""
        step = self.tip_step()

        def goes(tip: str, moved: dict | None, run: str = step["run"]) -> str:
            with tempfile.TemporaryDirectory() as d:
                here = Path(d)
                (here / "answer.json").write_text(json.dumps(moved))
                for name, says in (("git", f"printf '{tip}\\trefs/heads/main\\n'"), ("gh", "exit 1" if moved is None else 'cat "$ANSWER"')):
                    (here / name).write_text(f"#!/bin/sh\n{says}\n")
                    (here / name).chmod(0o755)
                env = {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "ANSWER": str(here / "answer.json"), "GITHUB_SHA": "aaa",
                       "GITHUB_OUTPUT": str(here / "out"), "GITHUB_REPOSITORY": "o/r", "GITHUB_SERVER_URL": "x", "DOCUMENTS": step["env"]["DOCUMENTS"]}
                subprocess.run(["bash", "-e", "-c", run], cwd=d, env=env, check=True, capture_output=True)
                return (here / "out").read_text().strip()

        def moved(*files, status="ahead", **more) -> dict:
            return {"status": status, "files": [{"filename": f, **more} for f in files]}
        docs = moved("docs/deploy.md", "mobile/README.md")
        self.assertEqual(goes("aaa", None), "go=true")
        self.assertEqual(goes("bbb", docs), "go=true")
        self.assertEqual(goes("bbb", moved()), "go=true")   # (an empty commit has no run either)
        for what, answer in {"code too": moved("docs/deploy.md", "web/src/reader.ts"), "main went back": moved("README.md", status="diverged"),
                             "code made a document": moved("docs/a.md", previous_filename="web/src/a.ts"), "GitHub does not say": None,
                             "more files than it lists": moved(*[f"docs/{i}.md" for i in range(300)])}.items():
            with self.subTest(what):
                self.assertEqual(goes("bbb", answer), "go=false")
        # broken input: a step that asks nothing about the files
        self.assertEqual(goes("bbb", moved("web/src/reader.ts"), step["run"].replace("test($documents)", "true")), "go=true")

    def test_the_readings_are_numbered_from_the_live_index(self):
        """The two steps themselves, with a `curl` that gives the live index and a `git` that gives the tags. What changed and what
        number that makes is web/test/readings_version.test.ts's."""
        steps = {s["id"]: s["run"] for s in self.ci["jobs"]["deploy"]["steps"] if "id" in s}
        index = {"schema": 6, "build": {"commit": "a", "date": "2026-12-28"}, "parts": [{"words": 1, "text": {"file": "t1"}, "stop": {"file": "s1"}}],
                 "layouts": {"indopak16": {"pages": [{"file": "p1"}], "options": {"warsh": {"file": "o1"}}}}, "more": {}}

        def said(live: str | None, commit: str = "aaa") -> str:
            with tempfile.TemporaryDirectory() as d:
                here = Path(d)
                (here / "site/data/v6").mkdir(parents=True)
                (here / "site/data/v6-ways").mkdir()
                (here / "web").symlink_to(ROOT / "web")
                (here / "site/build.json").write_text(json.dumps({"commit": commit}))
                (here / "site/data/v6/index.json").write_text(json.dumps(index))
                (here / "answer").write_text(live or "")
                for name, says in (("curl", "exit 22" if live is None else 'cat "$ANSWER" > live.json'), ("git", "printf 'x\\trefs/tags/data-v6.2.0\\n'")):
                    (here / name).write_text(f"#!/bin/sh\n{says}\n")
                    (here / name).chmod(0o755)
                env = {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "ANSWER": str(here / "answer"), "GITHUB_SHA": "aaa",
                       "GITHUB_OUTPUT": str(here / "out"), "SITE_URL": "x"}
                for run in (steps["data"], steps["version"].replace("${{ steps.data.outputs.schema }}", "v6")):
                    if subprocess.run(["bash", "-e", "-c", run], cwd=d, env=env, capture_output=True).returncode:
                        return "failed"
                out = dict(ln.split("=", 1) for ln in (here / "out").read_text().splitlines())
                self.assertEqual(json.loads((here / "site/data/v6/index.json").read_text())["build"]["version"], out["version"])
                return f"{out['version']} {out['tag']}".strip()

        live = copy.deepcopy(index)
        live["build"]["version"] = "6.2.0"
        self.assertEqual(said(json.dumps(live)), "6.2.0")
        live["parts"][0]["stop"]["file"] = "s0"
        self.assertEqual(said(json.dumps(live)), "6.3.0 data-v6.3.0")
        for what, answer in {"no index there": None, "a web page there": "<!doctype html>"}.items():
            with self.subTest(what):
                self.assertEqual(said(answer), "6.3.0 data-v6.3.0")
        self.assertEqual(said(json.dumps(live), commit="bbb"), "failed")


if __name__ == "__main__":
    unittest.main()
