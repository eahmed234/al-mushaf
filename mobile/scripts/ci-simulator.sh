#!/bin/bash
# CI only: install the built app in an iOS simulator, let the harness run by itself (ci-autostart.mjs), and collect its
# result JSON, a screenshot and the app's log.   ci-simulator.sh DERIVED_DATA OUT_DIR
# Exits 1 if no result appears in 10 minutes or a check other than d's storage half reports pass: false.
set -euo pipefail
dd="$1"; out="$2"; mkdir -p "$out"
app="$dd/Build/Products/Debug-iphonesimulator/App.app"
[ -d "$app" ] || { echo "ci-simulator: no app at $app"; exit 1; }
id=$(/usr/libexec/PlistBuddy -c "Print :CFBundleIdentifier" "$app/Info.plist")
udid=$(xcrun simctl list devices available -j | node -e '
  const d = JSON.parse(require("fs").readFileSync(0, "utf8")).devices;
  const all = Object.entries(d).filter(([k]) => /iOS/.test(k)).sort().reverse().flatMap(([, v]) => v);
  const p = all.find((x) => /^iPhone/.test(x.name)); if (!p) process.exit(1);
  console.error("ci-simulator: using", p.name, p.udid); console.log(p.udid);')
xcrun simctl boot "$udid" || true
xcrun simctl bootstatus "$udid" -b
xcrun simctl install "$udid" "$app"
xcrun simctl spawn "$udid" log stream --level debug --predicate 'eventMessage CONTAINS "SPIKE_RESULT" OR eventMessage CONTAINS "[spike]"' > "$out/device.log" 2>&1 &
logpid=$!
xcrun simctl launch "$udid" "$id"
data=$(xcrun simctl get_app_container "$udid" "$id" data)
result=""
for i in $(seq 1 120); do
  sleep 5
  result=$(ls "$data"/Documents/spike-result-*.json 2>/dev/null | head -1 || true)
  [ -n "$result" ] && break
  if [ $((i % 6)) -eq 0 ]; then xcrun simctl io "$udid" screenshot "$out/progress-$i.png" >/dev/null 2>&1 || true; fi
done
xcrun simctl io "$udid" screenshot "$out/final.png" || true
kill $logpid 2>/dev/null || true
if [ -z "$result" ]; then echo "ci-simulator: the harness wrote no result in 10 minutes (see the screenshots and device.log)"; exit 1; fi
cp "$result" "$out/spike-result.json"
node -e '
  const r = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
  let bad = 0;
  console.log("env:", JSON.stringify(r.env));
  for (const k of ["a", "b", "c", "d"]) {
    const x = r[k]; if (!x) { console.log(k + ": not run"); bad++; continue; }
    console.log(k + ":", x.pass ? "PASS" : "FAIL", x.error ?? "");
    if (!x.pass) bad++;
  }
  if (r.b?.ruwat) for (const [n, v] of Object.entries(r.b.ruwat)) console.log("b.", n, JSON.stringify({ cold: v.cold ?? v.first, median: v.median, p90: v.p90, max: v.max, failed: v.failed }));
  if (r.d) console.log("d.", JSON.stringify({ method: r.d.method, fetch: r.d.fetch, native: r.d.native, storage: r.d.storage }).slice(0, 1500));
  process.exit(bad ? 1 : 0);' "$out/spike-result.json"
