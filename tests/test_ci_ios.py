"""The iOS run is apart from the site: made of what CI built, untouched by the live site, waited for by nobody."""
import copy
import unittest

from mushaf_core import yamlio
from mushaf_core.paths import ROOT

FLOWS = ROOT / ".github/workflows"
FETCH = "node scripts/assets_from_site.mjs"


def load(name: str) -> dict:
    d = yamlio.safe_load((FLOWS / name).read_text(encoding="utf-8"))
    d["on"] = d.pop("on", None) or d.pop(True)   # (YAML reads a bare `on` as True)
    return d


def problems(ios: dict, retry: dict, ci: dict) -> list[str]:
    """What ties the iOS run to the live site or to the deploy, or hides a failed check: [] when nothing does."""
    out = []
    if set(ios["on"]) != {"workflow_run", "workflow_dispatch"} or ios["on"]["workflow_run"].get("workflows") != [ci["name"]] \
            or ios["on"]["workflow_run"].get("branches") != ["main"]:
        out.append(f"the iOS run must start after CI on main, or by hand: {ios['on']}")
    cond = str(ios["jobs"]["due"].get("if", ""))
    if "conclusion == 'success'" not in cond or "event == 'push'" not in cond:
        out.append(f"the iOS run must start only from a push whose CI passed: {cond!r}")
    steps = ios["jobs"]["simulator"]["steps"]
    lines = [ln.strip() for s in steps for ln in str(s.get("run", "")).split("\n")]
    if not any("download-artifact" in str(s.get("uses", "")) and s["with"].get("name") == "site" and "run-id" in s["with"] for s in steps):
        out.append("the app is not made of the site CI built")
    fetches = [ln for ln in lines if ln.startswith(FETCH)]
    if not fetches or not all("--dir" in ln for ln in fetches) or any("pages.dev" in ln for ln in lines):
        out.append(f"the app's data comes from the live site: {fetches}")
    if "node scripts/ios.mjs" not in lines or any("continue-on-error" in x for x in [ios["jobs"]["simulator"], *steps]):
        out.append("the checks are not run whole, or may fail unseen")
    if "secrets." in str(ios) + str(retry):
        out.append("the iOS run reads a secret")
    if retry["on"]["workflow_run"].get("workflows") != [ios["name"]]:
        out.append("the retry does not follow the iOS run")
    again = "\n".join(str(s.get("run", "")) for s in retry["jobs"]["again"]["steps"])
    if "head_repository.full_name == github.repository" not in str(retry["jobs"]["again"].get("if", "")):
        out.append("a fork's run would be started again")
    if "run_attempt <" not in str(retry["jobs"]["again"].get("if", "")):
        out.append("the retry has no end")
    if "(.steps | length) == 0" not in again or "not acquired by Runner" not in again \
            or again.index("not acquired by Runner") > again.index("rerun-failed-jobs"):
        out.append("a run that had its Mac would be started again")
    if any("ios" in str(j.get("needs", "")).lower() for j in ci["jobs"].values()):
        out.append("CI waits for the iOS run")
    return out


def line(job: str, old: str, new: str, flow: int = 0):
    def edit(*flows):
        hit = [s for s in flows[flow]["jobs"][job]["steps"] if old in str(s.get("run", ""))]
        assert hit, (job, old)
        for s in hit:
            s["run"] = s["run"].replace(old, new)
    return edit


class IosApart(unittest.TestCase):
    def setUp(self):
        self.flows = load("ios.yml"), load("ios-retry.yml"), load("ci.yml")

    def test_the_workflows_as_they_are(self):
        self.assertEqual(problems(*self.flows), [])

    def test_broken_workflows_are_caught(self):
        broken_ones = {
            "a run at the push, beside the deploy": lambda i, r, c: i["on"].update(push={"branches": ["main"]}),
            "a run of a commit whose CI failed": lambda i, r, c: i["jobs"]["due"].pop("if"),
            "data from the live site": line("simulator", ' --dir "$SITE"', ""),
            "data from the live site by name": line("simulator", '--dir "$SITE"', "--dir x --site https://al-mushaf.pages.dev"),
            "no artifact": lambda i, r, c: i["jobs"]["simulator"].update(
                steps=[s for s in i["jobs"]["simulator"]["steps"] if "download-artifact" not in str(s.get("uses", ""))]),
            "some of the checks": line("simulator", "node scripts/ios.mjs", "node scripts/ios.mjs --only ab"),
            "a check that may fail": lambda i, r, c: i["jobs"]["simulator"]["steps"][-3].update({"continue-on-error": True}),
            "a secret": lambda i, r, c: i["jobs"]["simulator"].update(env={"T": "${{ secrets.CLOUDFLARE_API_TOKEN }}"}),
            "a retry of a fork's run": lambda i, r, c: r["jobs"]["again"].update({"if": "github.event.workflow_run.run_attempt < 5"}),
            "a retry without end": lambda i, r, c: r["jobs"]["again"].update({"if": "true"}),
            "a retry of a failed check": line("again", "(.steps | length) == 0", "true", flow=1),
            "a retry for any reason": line("again", "not acquired by Runner", "", flow=1),
            "a deploy that waits for a Mac": lambda i, r, c: c["jobs"]["deploy"].update(needs=["tests", "site", "ios"]),
        }
        for what, edit in broken_ones.items():
            with self.subTest(what):
                flows = copy.deepcopy(self.flows)
                edit(*flows)
                self.assertTrue(problems(*flows), what)


if __name__ == "__main__":
    unittest.main()
