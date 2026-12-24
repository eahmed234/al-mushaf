import { createHash } from "node:crypto";
import { cpSync, existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, resolve } from "node:path";
import { defineConfig, transformWithEsbuild, type Plugin } from "vite";
import { shellOf } from "./src/sw.ts";
import { appSite } from "./scripts/site_files.ts";

const pub = fileURLToPath(new URL("./public/", import.meta.url));
/** The font is requested as `hb-madina.otf?v={this}` (src/demo.ts), so that _headers may let a browser keep it for good: a
 *  new font is a new URL. */
const versionOf = (font: string) => (existsSync(join(pub, font)) ? createHash("sha256").update(readFileSync(join(pub, font))).digest("hex").slice(0, 12) : "none");
const fontV = versionOf("hb-madina.otf");
/** The same for the IndoPak script's font, `indopak.otf?v={this}`. */
const fontIpV = versionOf("indopak.otf");

/** The service worker's kill switch (docs/deploy.md): `true`, and the next deploy's sw.js removes every installed
 *  worker and its caches; the page registers none. */
export const SW_OFF = false;

/** The web build's `sw.js` (src/sw.ts, types stripped, no imports), with the files of this build's shell and their hash
 *  written into it, so that any change of the page, a bundle, the font or an icon is a new worker. */
function serviceWorker(): Plugin {
  let out = "";
  return {
    name: "al-mushaf-sw",
    apply: "build",
    configResolved(c) { out = resolve(c.root, c.build.outDir); },
    async closeBundle() {
      if (!existsSync(join(out, "index.html"))) return;   // the build failed
      const files = readdirSync(out, { recursive: true, encoding: "utf8" }).map((f) => f.split("\\").join("/"));
      const shell = shellOf(files, fontV === "none" ? null : fontV);
      const h = createHash("sha256");
      // assets and the font carry their hash in their URL; the rest is hashed by its bytes
      for (const url of shell) h.update(url).update(url.startsWith("/assets/") || url.includes("?v=") ? "" : readFileSync(join(out, url === "/" ? "index.html" : url)));
      const src = fileURLToPath(new URL("./src/sw.ts", import.meta.url));
      const { code } = await transformWithEsbuild(readFileSync(src, "utf8"), src, {
        format: "iife", target: "es2022", sourcemap: false,
        define: { __SHELL_ID__: JSON.stringify(h.digest("hex").slice(0, 12)), __SHELL__: JSON.stringify(shell), __SW_OFF__: String(SW_OFF) },
      });
      writeFileSync(join(out, "sw.js"), code);
    },
  };
}

/** `vite build --mode app` (npm run build:app): the same index.html and screens, entered through src/app.ts instead
 *  of src/web.ts (which starts src/demo.ts), into dist-app/ with the renderer, the fonts, site.json and pack/v{schema}/ (the packs of every
 *  rāwī, the app's seed: src/store.ts reads them from inside the app and syncs newer files from the site), madd/v{schema}/ (the
 *  signs' data of the same pages: src/madd_data.ts `useMaddSeed`) but no
 *  page/ and no second page layout: the app's site.json lists the default one only. Needs web/public/ from `npm run assets`. */
function appBuild(): Plugin {
  return {
    name: "al-mushaf-app",
    apply: "build",
    // the app's entry, and none of the site's install tags (the manifest and icons are not in the app)
    transformIndexHtml: { order: "pre", handler: (html) => html.replace('src="/src/web.ts"', 'src="/src/app.ts"')
      .replace(/^[ \t]*<(?:link rel="(?:manifest|icon|apple-touch-icon)"|meta name="(?:apple-)?mobile-web-app-[a-z-]+")[^>]*>\r?\n/gm, "") },
    generateBundle() {
      const need = (f: string) => { if (!existsSync(join(pub, f))) throw new Error(`web/public/${f} is missing: run npm run assets first`); return readFileSync(join(pub, f)); };
      this.emitFile({ type: "asset", fileName: "hb-madina.otf", source: need("hb-madina.otf") });
      this.emitFile({ type: "asset", fileName: "hb-madina.otf.LICENSE.txt", source: need("hb-madina.otf.LICENSE.txt") });
      this.emitFile({ type: "asset", fileName: "indopak.otf", source: need("indopak.otf") });
      this.emitFile({ type: "asset", fileName: "indopak.otf.LICENSE.txt", source: need("indopak.otf.LICENSE.txt") });
      // site.json without page views: the app has no page/ folder, so every page of every rāwī must be in a pack
      const site = JSON.parse(need("site.json").toString("utf8"));
      const views = Object.keys(site.views?.ruwat ?? {});
      if (views.length) throw new Error(`site.json lists page views without a pack for ${views.join(", ")}: the app does not ship page/`);
      this.emitFile({ type: "asset", fileName: "site.json", source: JSON.stringify(appSite(site)) });
      // the āyah indexes of Go to (one per numbering), as site.json names them
      for (const f of new Set(Object.values(site.ayat ?? {}).map((a: any) => a.file as string)))
        this.emitFile({ type: "asset", fileName: f, source: need(f) });
      // the verses that give the rulings (src/shawahid.ts), as site.json names them
      if (site.shawahid) this.emitFile({ type: "asset", fileName: site.shawahid, source: need(site.shawahid) });
    },
    closeBundle() {
      const out = fileURLToPath(new URL("./dist-app/", import.meta.url));
      if (!existsSync(join(pub, "pack"))) throw new Error("web/public/pack/ is missing: run npm run assets first");
      if (!existsSync(join(pub, "madd"))) throw new Error("web/public/madd/ is missing: run npm run assets first");
      for (const d of ["pack", "madd"]) cpSync(join(pub, d), join(out, d), { recursive: true });
      if (readdirSync(out).includes("page")) throw new Error("dist-app/ must hold no page/");
    },
  };
}

// harfbuzzjs finds its WASM with new URL("harfbuzz.wasm", import.meta.url): keep it out of the dependency
// pre-bundle so that URL still points next to it. It also uses top-level await, hence es2022.
export default defineConfig(({ command, mode }) => ({
  define: { __FONT_V__: JSON.stringify(fontV), __FONT_IP_V__: JSON.stringify(fontIpV), __SW__: JSON.stringify(command === "build" && mode !== "app" && !SW_OFF) },
  optimizeDeps: { exclude: ["harfbuzzjs"] },
  build: { target: "es2022", ...(mode === "app" ? { outDir: "dist-app" } : {}) },
  ...(mode === "app" ? { publicDir: false, plugins: [appBuild()] } : { plugins: [serviceWorker()] }),
  // (besides web/ itself: the pause signs' table, src/pause_table.ts)
  server: { fs: { strict: true, allow: [".", "../data/layout"] } },
}));
