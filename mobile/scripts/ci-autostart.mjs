// CI only: make the app open on the harness's automatic run (all checks, then the JSON export), with a shorter long
// run. Changes capacitor.config.json in the checkout; never commit the result.
import { readFileSync, writeFileSync } from "node:fs";
const f = new URL("../capacitor.config.json", import.meta.url);
const c = JSON.parse(readFileSync(f, "utf8"));
c.server.appStartPath = "/spike/index.html?auto=1&turns=20&long=40";
writeFileSync(f, JSON.stringify(c, null, 2) + "\n");
console.log("ci-autostart: appStartPath =", c.server.appStartPath);
