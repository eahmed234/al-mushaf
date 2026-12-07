#!/bin/bash
# Optional, for a Mac: install the built app in an iOS simulator, let the harness run by itself (www/spike/autorun.json, written by
# autostart.mjs before the build), and collect its result JSON, screenshots and the app's output.
#   simulator.sh DERIVED_DATA OUT_DIR
# Exits 1 if no result appears in 10 minutes or any of checks a-d reports pass: false (in the simulator d's storage
# half runs too: the Filesystem plugin is there).
# Check e's pages (autorun.json "pages"): after the result is exported the harness shows each page full screen, writes
# Documents/spike-shot-<n>-<rawi>-p<page>.marker once it is drawn and holds it a few seconds; this script screenshots
# on each new marker to e-<rawi>-p<page>.png, then stops at Documents/spike-e-result.json (or 150 s without a new marker).
# It never changes the exit code. Written on Linux, never run on a Mac.
# The Mac user's name is redacted (<user>) in the log files and result JSON it copies (scripts/redact.sed); screenshots are
# not edited and may show it.
set -euo pipefail
dd="$1"; out="$2"; mkdir -p "$out"
here=$(cd "$(dirname "$0")" && pwd)
# replace the user-name segment of /Users/<name>/ in a file, in place (BSD and GNU sed both take -E and -f)
redact_file() { [ -f "$1" ] || return 0; sed -E -f "$here/redact.sed" "$1" > "$1.redacted" && mv "$1.redacted" "$1"; }
# absolute: simctl launch's --stdout / --stderr with a relative path fails the launch ("Process failed to launch",
# FBSOpenApplicationServiceErrorDomain code 3; Xcode 27.2, 2026-12-07)
out=$(cd "$out" && pwd)
app="$dd/Build/Products/Debug-iphonesimulator/App.app"
if [ ! -d "$app" ]; then
  echo "simulator: no app at $app; .app bundles under $dd/Build/Products:"
  find "$dd/Build/Products" -maxdepth 2 -name '*.app' -print || true
  exit 1
fi
id=$(/usr/libexec/PlistBuddy -c "Print :CFBundleIdentifier" "$app/Info.plist")
echo "simulator: app $app, bundle id $id"
# the newest available iOS runtime (compared as version numbers), its first iPhone
udid=$(xcrun simctl list devices available -j | node -e '
  const d = JSON.parse(require("fs").readFileSync(0, "utf8")).devices;
  const ver = (k) => (/iOS-(\d+)-(\d+)/.exec(k) || []).slice(1).map(Number);
  const rts = Object.keys(d).filter((k) => /SimRuntime\.iOS-/.test(k) && ver(k)[0] >= 16)
    .sort((a, b) => { const x = ver(a), y = ver(b); return y[0] - x[0] || y[1] - x[1]; });
  for (const k of rts) {
    const p = d[k].find((x) => /^iPhone/.test(x.name));
    if (p) { console.error("simulator: using", p.name, k, p.udid); console.log(p.udid); process.exit(0); }
  }
  console.error("simulator: no available iPhone simulator with iOS 16 or later; runtimes:", Object.keys(d).join(", "));
  process.exit(1);')
xcrun simctl boot "$udid" 2>/dev/null || true
xcrun simctl bootstatus "$udid" -b
xcrun simctl install "$udid" "$app"
# the system log (WebKit, Capacitor's os_log lines) and the app's own output (Capacitor prints console lines to stdout)
xcrun simctl spawn "$udid" log stream --level debug --predicate 'process == "App" OR process CONTAINS "WebContent"' > "$out/device.log" 2>&1 &
logpid=$!
xcrun simctl launch --stdout="$out/app-stdout.log" --stderr="$out/app-stderr.log" "$udid" "$id"
data=$(xcrun simctl get_app_container "$udid" "$id" data)
# results, markers and e result of an earlier run in this container (the harness needs many seconds before it writes new ones)
rm -f "$data"/Documents/spike-result-*.json "$data"/Documents/spike-shot-*.marker "$data"/Documents/spike-e-result.json
result=""
for i in $(seq 1 120); do
  sleep 5
  result=$(ls "$data"/Documents/spike-result-*.json 2>/dev/null | head -1 || true)
  [ -n "$result" ] && break
  if [ $((i % 6)) -eq 0 ]; then xcrun simctl io "$udid" screenshot "$out/progress-$i.png" >/dev/null 2>&1 || true; fi
done
xcrun simctl io "$udid" screenshot "$out/final.png" || true
if [ -n "$result" ]; then cp "$result" "$out/spike-result.json"; fi
# check e: screenshot each page the harness reports on screen (the export is already copied; nothing here can lose it)
if [ -n "$result" ] && node -e 'const r = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")); process.exit(r.autorun && r.autorun.pages ? 0 : 1)' "$out/spike-result.json" 2>/dev/null; then
  echo "simulator: waiting for check e's pages"
  seen=" "; last=$(date +%s); finished=0
  while :; do
    for m in "$data"/Documents/spike-shot-*.marker; do
      [ -e "$m" ] || continue
      n=$(basename "$m" .marker)
      case "$seen" in *" $n "*) continue ;; esac
      seen="$seen$n "
      # spike-shot-<n>-<rawi>-p<page> -> e-<rawi>-p<page>.png
      name="e-$(echo "$n" | sed -E 's/^spike-shot-[0-9]+-//').png"
      xcrun simctl io "$udid" screenshot "$out/$name" >/dev/null 2>&1 && echo "simulator: $name" || echo "simulator: screenshot $name failed"
      last=$(date +%s)
    done
    [ "$finished" = 1 ] && break
    if [ -e "$data/Documents/spike-e-result.json" ]; then finished=1; continue; fi   # one more pass for markers written just before
    if [ $(( $(date +%s) - last )) -gt 150 ]; then echo "simulator: check e: no new page for 150 s, giving up"; break; fi
    sleep 1
  done
  [ -e "$data/Documents/spike-e-result.json" ] && cp "$data/Documents/spike-e-result.json" "$out/e-result.json"
fi
kill $logpid 2>/dev/null || true
for f in "$out/app-stdout.log" "$out/app-stderr.log" "$out/device.log" "$out/spike-result.json" "$out/e-result.json"; do redact_file "$f"; done
if [ -z "$result" ]; then echo "simulator: the harness wrote no result in 10 minutes (see the screenshots, app-stdout.log and device.log)"; exit 1; fi
# the field names are those harness/harness.js writes
node -e '
  const r = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
  const ms = (x) => (x == null ? "n/a" : Math.round(x) + " ms");
  let bad = 0;
  console.log("env:", JSON.stringify(r.env));
  console.log("mirror:", JSON.stringify(r.mirror), "autorun:", JSON.stringify(r.autorun ?? null));
  if (r.previousRun) console.log("previous run did not finish:", JSON.stringify(r.previousRun));
  for (const k of ["a", "b", "c", "d"]) {
    const x = r[k]; if (!x) { console.log(k + ": not run"); bad++; continue; }
    console.log(k + ":", x.pass ? "PASS" : "FAIL", x.error ?? "");
    if (!x.pass) bad++;
  }
  if (r.a) console.log("a.", JSON.stringify({ wasm: r.a.wasm, font: r.a.font, drawn: r.a.demo?.firstDrawMs, screen: r.a.demo?.screen, errors: r.a.errors }).slice(0, 1500));
  if (r.b?.ruwat) for (const [n, v] of Object.entries(r.b.ruwat))
    console.log("b.", n, "first page", ms(v.coldFirstDrawMs), "turn median", ms(v.turn?.median), "p90", ms(v.turn?.p90), "max", ms(v.turn?.max), "failed", v.failed, v.coldError ?? "");
  if (r.c) console.log("c.", r.c.rawi, `p${r.c.from}-${r.c.to}`, "in", r.c.seconds?.toFixed?.(1), "s, turn median", ms(r.c.turn?.median), "failed", r.c.failed, r.c.error ?? "");
  if (r.autorun?.pages) console.log("e. pages on screen (not part of the exit code): see e-*.png and e-result.json");
  if (r.d) console.log("d.", JSON.stringify({ method: r.d.method, cors: r.d.cors, index: r.d.index, conditional: r.d.conditional, download: r.d.download, storage: r.d.storage, error: r.d.error }).slice(0, 2500));
  process.exit(bad ? 1 : 0);' "$out/spike-result.json"
