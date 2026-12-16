// The job summary of .github/workflows/ios.yml: a short markdown table from mobile/report/ios/result.json (stdout).
import { existsSync, readFileSync } from "node:fs";
const f = process.argv[2] ?? new URL("../report/ios/result.json", import.meta.url).pathname;
if (!existsSync(f)) { console.log("### iOS simulator run\n\nNo result.json: the run stopped before the checks (see the job log)."); process.exit(0); }
const r = JSON.parse(readFileSync(f, "utf8"));
const mb = (n) => (n == null ? "n/a" : (n / 1e6).toFixed(1) + " MB");
const L = [`### iOS simulator run: ${r.pass ? "all checks passed" : "FAILED"}`, ""];
if (r.error) L.push("Error: `" + r.error.split("\n")[0].slice(0, 300) + "`", "");
L.push(`Xcode: ${r.run?.xcode ?? "n/a"}  `, `Simulator: ${r.run?.device?.name ?? "n/a"}, ${r.run?.device?.runtime ?? "n/a"}  `, `macOS: ${r.run?.macos ?? "n/a"}  `, `Build: ${r.build?.xcodebuild ?? "n/a"}; web build ${mb(r.build?.webBytes)}, App.app ${mb(r.sizes?.appBundleBytes)}; ${r.run?.seconds ?? "?"} s`, "");
L.push("| check | result | detail |", "| --- | --- | --- |");
for (const [k, v] of Object.entries(r.checks ?? {})) {
  const d = v.error ? v.error.split("\n")[0] : v.status ?? (v.pageTurnMs ? `first page ${v.timeToFirstPageFromLaunchCommandMs} ms, turn median ${v.pageTurnMs.median} ms` : v.header ?? "");
  L.push(`| ${k} | ${v.pass ? "PASS" : "FAIL"} | ${String(d).replace(/\|/g, "/").slice(0, 160)} |`);
}
L.push("", `Page errors logged by the page: ${r.pageErrorsCount ?? "n/a"}. Numbers are iOS simulator numbers. Evidence: the \`ios-report\` artifact.`);
console.log(L.join("\n"));
