// Add the iOS test probe to a copy of the web build (never to web/dist-app itself): one <script> tag in index.html, the
// probe next to it and its parameters as /ios-test.json (Capacitor iOS cannot start on a URL with a query, so parameters
// come from the bundle). See ios-test/probe.js.
import { cpSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const probe = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "ios-test", "probe.js");

export function addProbe(dir, params) {
  const f = join(dir, "index.html");
  const html = readFileSync(f, "utf8");
  if (!html.includes("<head>")) throw new Error("index.html has no <head> to put the probe's script tag in");
  writeFileSync(f, html.replace("<head>", '<head>\n  <script src="/ios-probe.js"></script>'));
  cpSync(probe, join(dir, "ios-probe.js"));
  writeFileSync(join(dir, "ios-test.json"), JSON.stringify(params));
}
