import { createHash } from "node:crypto";
import { cpSync, existsSync, readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { defineConfig, type Plugin } from "vite";

const pub = fileURLToPath(new URL("./public/", import.meta.url));
/** The font is requested as `hb-madina.otf?v={this}` (src/demo.ts), so that _headers may let a browser keep it for good: a
 *  new font is a new URL. */
const fontV = existsSync(join(pub, "hb-madina.otf")) ? createHash("sha256").update(readFileSync(join(pub, "hb-madina.otf"))).digest("hex").slice(0, 12) : "none";

/** `vite build --mode app` (npm run build:app): the same index.html and screens, entered through src/app.ts instead
 *  of src/web.ts (which starts src/demo.ts), into dist-app/ with the renderer, the font, site.json and pack/v{schema}/ (the packs of every
 *  rāwī, the app's seed: src/store.ts reads them from inside the app and syncs newer files from the site) but no
 *  page/. Needs web/public/ from `npm run assets`. */
function appBuild(): Plugin {
  return {
    name: "al-mushaf-app",
    apply: "build",
    transformIndexHtml: { order: "pre", handler: (html) => html.replace('src="/src/web.ts"', 'src="/src/app.ts"') },
    generateBundle() {
      const need = (f: string) => { if (!existsSync(join(pub, f))) throw new Error(`web/public/${f} is missing: run npm run assets first`); return readFileSync(join(pub, f)); };
      this.emitFile({ type: "asset", fileName: "hb-madina.otf", source: need("hb-madina.otf") });
      this.emitFile({ type: "asset", fileName: "hb-madina.otf.LICENSE.txt", source: need("hb-madina.otf.LICENSE.txt") });
      // site.json without page views: the app has no page/ folder, so every page of every rāwī must be in a pack
      const site = JSON.parse(need("site.json").toString("utf8"));
      const views = Object.keys(site.views?.ruwat ?? {});
      if (views.length) throw new Error(`site.json lists page views without a pack for ${views.join(", ")}: the app does not ship page/`);
      this.emitFile({ type: "asset", fileName: "site.json", source: JSON.stringify(site) });
      // the āyah indexes of Go to (one per numbering), as site.json names them
      for (const f of new Set(Object.values(site.ayat ?? {}).map((a: any) => a.file as string)))
        this.emitFile({ type: "asset", fileName: f, source: need(f) });
    },
    closeBundle() {
      const out = fileURLToPath(new URL("./dist-app/", import.meta.url));
      if (!existsSync(join(pub, "pack"))) throw new Error("web/public/pack/ is missing: run npm run assets first");
      cpSync(join(pub, "pack"), join(out, "pack"), { recursive: true });
      if (readdirSync(out).includes("page")) throw new Error("dist-app/ must hold no page/");
    },
  };
}

// harfbuzzjs finds its WASM with new URL("harfbuzz.wasm", import.meta.url): keep it out of the dependency
// pre-bundle so that URL still points next to it. It also uses top-level await, hence es2022.
export default defineConfig(({ mode }) => ({
  define: { __FONT_V__: JSON.stringify(fontV) },
  optimizeDeps: { exclude: ["harfbuzzjs"] },
  build: { target: "es2022", ...(mode === "app" ? { outDir: "dist-app" } : {}) },
  ...(mode === "app" ? { publicDir: false, plugins: [appBuild()] } : {}),
  server: { fs: { strict: true } },
}));
