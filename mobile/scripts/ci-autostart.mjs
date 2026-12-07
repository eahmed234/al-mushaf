// CI only: make the harness run by itself when the app opens (all checks, then the JSON export), with a shorter long
// run. Writes www/spike/autorun.json, which the harness reads at start; run it after `npm run mirror` (which replaces
// www/) and before `npx cap add ios` / `npx cap sync ios` (which copy www/ into the app).
// Not a query on server.appStartPath: Capacitor iOS appends that path to a file path and checks the file exists
// (CAPInstanceConfiguration.appStartFileURL), so "/spike/index.html?auto=1" stops the app at launch.
import { existsSync, writeFileSync } from "node:fs";
const dir = new URL("../www/spike/", import.meta.url);
if (!existsSync(new URL("index.html", dir))) { console.error("ci-autostart: no www/spike/index.html: run npm run mirror first"); process.exit(1); }
const auto = { auto: 1, turns: 20, long: 40 };
writeFileSync(new URL("autorun.json", dir), JSON.stringify(auto) + "\n");
console.log("ci-autostart: www/spike/autorun.json =", JSON.stringify(auto));
