// Optional: make the harness run by itself when the app opens (all checks, then the JSON export, then check e's pages on screen). Writes www/spike/autorun.json, which the harness reads at start; run it after `npm run mirror` (which replaces
// www/) and before `npx cap add ios` / `npx cap sync ios` (which copy www/ into the app).
// Not a query on server.appStartPath: Capacitor iOS appends that path to a file path and checks the file exists
// (CAPInstanceConfiguration.appStartFileURL), so "/spike/index.html?auto=1" stops the app at launch.
import { existsSync, writeFileSync } from "node:fs";
const dir = new URL("../www/spike/", import.meta.url);
if (!existsSync(new URL("index.html", dir))) { console.error("autostart: no www/spike/index.html: run npm run mirror first"); process.exit(1); }
// pages: check e's five pages, shown full screen after the export so simulator.sh can screenshot them
const auto = { auto: 1, turns: 20, long: 100, pages: "hafs:3,warsh:3,hafs:300,warsh:50,warsh:600" };
writeFileSync(new URL("autorun.json", dir), JSON.stringify(auto) + "\n");
console.log("autostart: www/spike/autorun.json =", JSON.stringify(auto));
