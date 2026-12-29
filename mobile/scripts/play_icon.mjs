// The Play listing's icon: the app's mark on a full square, opaque (Play rounds it itself), 512 px. Drawn from the same art as
// the other icons (web/scripts/icons.ts) and tracked, in resources/play/. Needs rsvg-convert.
//   node scripts/play_icon.mjs
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { decodePng, encodePng, mobileIcons, opaque, svg } from "../../web/scripts/icons.ts";

const out = fileURLToPath(new URL("../resources/play/", import.meta.url));
mkdirSync(out, { recursive: true });
const png = execFileSync("rsvg-convert", [], { input: svg({ ...mobileIcons()["ios/AppIcon-1024.png"], size: 512 }) });
writeFileSync(`${out}icon-512.png`, encodePng(opaque(decodePng(png))));
console.log("play icon: resources/play/icon-512.png");
