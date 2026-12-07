// The redaction of the Mac user's name in file URIs: harness/redact.js (the harness) and scripts/redact.sed
// (simulator.sh, for the collected files) must change a home path and leave everything else alone, and agree.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import "../harness/redact.js";

const redact = globalThis.spikeRedact;
const SED = new URL("../scripts/redact.sed", import.meta.url).pathname;
const CHANGED = [
  ["file:///Users/jane/Library/Developer/CoreSimulator/Devices/X/data/Documents/a.json", "file:///Users/<user>/Library/Developer/CoreSimulator/Devices/X/data/Documents/a.json"],
  ["⚡️  TO JS {\"uri\":\"file:\\/\\/\\/Users\\/jane\\/Library\\/x\"}", "⚡️  TO JS {\"uri\":\"file:\\/\\/\\/Users\\/<user>\\/Library\\/x\"}"],
  ["stored: /Users/jane.doe-2/Library and /Users/bob/x", "stored: /Users/<user>/Library and /Users/<user>/x"],
];
const UNCHANGED = [
  "file:///Users/<user>/Library/x",              // already redacted
  "capacitor://localhost/spike/index.html",
  "/home/jane/Library/x",                         // not a macOS home path
  "Users of the demo; /Usersx/jane",
  "",
];

test("redact: a home path loses the user name, in plain and JSON-escaped form", () => {
  for (const [from, to] of CHANGED) assert.equal(redact(from), to);
});
test("redact: text without a home path is left alone, and redacting twice changes nothing more", () => {
  for (const t of UNCHANGED) assert.equal(redact(t), t);
  for (const [, to] of CHANGED) assert.equal(redact(to), to);
});
test("redact.sed (used by simulator.sh) gives the same answers as the harness helper", (t) => {
  const probe = spawnSync("sed", ["--version"]);
  if (probe.error) return t.skip("no sed here");
  for (const x of [...CHANGED.map((c) => c[0]), ...UNCHANGED]) {
    const r = spawnSync("sed", ["-E", "-f", SED], { input: x + "\n", encoding: "utf8" });
    assert.equal(r.stdout, redact(x) + "\n", x);
  }
});
test("redact: the committed reports hold no user name (a file with one would fail this)", () => {
  for (const f of ["simulator/spike-result.json", "simulator-2/spike-result.json", "simulator-2/app-stdout.log", "simulator-2/app-stderr.log"]) {
    const text = readFileSync(new URL(`../report/${f}`, import.meta.url), "utf8");
    assert.equal(redact(text), text, f);
  }
});
