"""The CI workflow publishes the site only when every check passed, and publishes what `site` built (docs/deploy.md)."""
import copy
import unittest

import yaml

from mushaf_core.paths import ROOT

WORKFLOW = ROOT / ".github/workflows/ci.yml"
CHECKS = {"python", "record", "web", "site"}


def problems(ci: dict) -> list[str]:
    """What is wrong with the workflow's deploy gate: [] when it is right."""
    jobs, out = ci["jobs"], []
    deploy = jobs.get("deploy", {})
    if set(deploy.get("needs", [])) != CHECKS:
        out.append(f"deploy must need exactly {sorted(CHECKS)}: {deploy.get('needs')}")
    cond = str(deploy.get("if", ""))
    if "refs/heads/main" not in cond or "'push'" not in cond:
        out.append(f"deploy must run only on a push to main: {cond!r}")
    steps = [str(s.get("run", "")) + str(s.get("uses", "")) for s in deploy.get("steps", [])]
    if not any("wrangler" in s and "pages deploy" in s for s in steps):
        out.append("deploy does not run wrangler pages deploy")
    if not any("download-artifact" in s for s in steps):
        out.append("deploy does not publish the artifact of `site`")
    if "CLOUDFLARE_API_TOKEN" not in str(deploy.get("env", {})):
        out.append("deploy does not read the secret CLOUDFLARE_API_TOKEN")
    site = "\n".join(str(s.get("run", "")) for s in jobs.get("site", {}).get("steps", []))
    for need in ("render.pack build", "render.pack prove", "checks.api", "npm test", "npm run build"):
        if need not in site:
            out.append(f"`site` does not run {need}")
    uploads = [s for s in jobs.get("site", {}).get("steps", []) if "upload-artifact" in str(s.get("uses", ""))]
    if not any(s.get("with", {}).get("name") == "site" for s in uploads):
        out.append("`site` does not upload the artifact `site`")
    return out


class DeployGate(unittest.TestCase):
    def setUp(self):
        self.ci = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))

    def test_the_workflow_as_it_is(self):
        self.assertEqual(problems(self.ci), [])

    def test_broken_workflows_are_caught(self):
        for what, edit in {
            "a deploy that does not wait for the site": lambda c: c["jobs"]["deploy"]["needs"].remove("site"),
            "a deploy that does not wait for the record": lambda c: c["jobs"]["deploy"]["needs"].remove("record"),
            "a deploy on every branch": lambda c: c["jobs"]["deploy"].pop("if"),
            "a site that does not prove the packs": lambda c: [s.update(run=s["run"].replace("render.pack prove", "true"))
                                                              for s in c["jobs"]["site"]["steps"] if "run" in s],
            "a site whose artifact is not uploaded": lambda c: c["jobs"]["site"]["steps"].pop(
                next(i for i, s in enumerate(c["jobs"]["site"]["steps"]) if "upload-artifact" in str(s.get("uses", "")))),
        }.items():
            with self.subTest(what):
                broken = copy.deepcopy(self.ci)
                edit(broken)
                self.assertTrue(problems(broken), what)

    def test_the_old_command_is_retired(self):
        import json
        script = json.loads((ROOT / "web/package.json").read_text(encoding="utf-8"))["scripts"]["deploy"]
        self.assertNotIn("wrangler", script)
        self.assertIn("exit 1", script)


if __name__ == "__main__":
    unittest.main()
