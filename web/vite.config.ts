import { createHash } from "node:crypto";
import { cpSync, existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, resolve } from "node:path";
import { defineConfig, transformWithEsbuild, type Connect, type Plugin } from "vite";
import { fileOf, shellOf } from "./src/sw.ts";
import { landingPlugin } from "./scripts/landing_html.ts";
import { decisionsPlugin } from "./scripts/decisions_html.ts";
import { appSiteProblems, baseOf, layoutCredit, LAYOUTS } from "./scripts/site_files.ts";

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

/** The site's three pages (docs/design.md): the landing page (landing.html) at /, the app (index.html) at /read/, and
 *  where the books differ (decisions.html, unlisted) at /decisions/. The sources keep their names; the build writes the
 *  app to read/index.html, the landing page to index.html and the third to decisions/index.html. The app build (--mode
 *  app) has index.html alone and none of this. */
const SITE_PAGES = { index: fileURLToPath(new URL("./index.html", import.meta.url)), landing: fileURLToPath(new URL("./landing.html", import.meta.url)),
  decisions: fileURLToPath(new URL("./decisions.html", import.meta.url)) };

/** What an address of `vite dev` (the sources, `dev`) or `vite preview` (the built site) stands for: /read is sent on to
 *  /read/ and /decisions to /decisions/; under dev / is landing.html, /read/ index.html and /decisions/ decisions.html.
 *  Null: as it is. */
export function siteAddress(url: string, dev: boolean): { to: string } | { as: string } | null {
  const q = url.indexOf("?"), path = q < 0 ? url : url.slice(0, q), query = q < 0 ? "" : url.slice(q);
  if (path === "/read" || path === "/decisions") return { to: `${path}/${query}` };
  // (`?html-proxy`: Vite's own requests for what a page holds inline)
  if (!dev || /[?&]html-proxy\b/.test(query)) return null;
  const as = path === "/" || path === "/index.html" ? "/landing.html" : path === "/read/" || path === "/read/index.html" ? "/index.html"
    : path === "/decisions/" || path === "/decisions/index.html" ? "/decisions.html" : null;
  return as ? { as: as + query } : null;
}

function sitePages(): Plugin {
  const serve = (dev: boolean): Connect.NextHandleFunction => (req, res, next) => {
    const at = siteAddress(req.url ?? "/", dev);
    if (at && "to" in at) { res.writeHead(301, { Location: at.to }); res.end(); return; }
    if (at) req.url = at.as;
    next();
  };
  return {
    name: "al-mushaf-pages",
    configureServer(s) { s.middlewares.use(serve(true)); },
    configurePreviewServer(s) { s.middlewares.use(serve(false)); },
    generateBundle: {
      order: "post",   // (after Vite has made the three pages of the sources)
      handler(_, bundle) {
        const app = bundle["index.html"], landing = bundle["landing.html"], decisions = bundle["decisions.html"];
        if (!app || !landing || !decisions) this.error("the site build has not all its pages, index.html, landing.html and decisions.html");
        app.fileName = "read/index.html";
        landing.fileName = "index.html";
        decisions.fileName = "decisions/index.html";
      },
    },
  };
}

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
      // assets and the font carry their hash in their URL; the rest (both pages among it) is hashed by its bytes
      for (const url of shell) h.update(url).update(url.startsWith("/assets/") || url.includes("?v=") ? "" : readFileSync(join(out, fileOf(url))));
      const src = fileURLToPath(new URL("./src/sw.ts", import.meta.url));
      const { code } = await transformWithEsbuild(readFileSync(src, "utf8"), src, {
        format: "iife", target: "es2022", sourcemap: false,
        define: { __SHELL_ID__: JSON.stringify(h.digest("hex").slice(0, 12)), __SHELL__: JSON.stringify(shell), __SW_OFF__: String(SW_OFF) },
      });
      writeFileSync(join(out, "sw.js"), code);
    },
  };
}

/** The licences of the app's own faces (src/tokens.css: src/fonts/, which Vite puts in assets/ under hashed names, so the
 *  worker's shell holds them): web/licenses/{name}-OFL.txt, published as {name}.woff2.LICENSE.txt at the root, as
 *  hb-madina.otf's is beside it. A font there with no licence fails the build. */
export function fontLicences(): Plugin {
  return {
    name: "al-mushaf-font-licences",
    apply: "build",
    generateBundle() {
      const here = (f: string) => fileURLToPath(new URL(f, import.meta.url));
      for (const font of readdirSync(here("./src/fonts/")).sort())
        this.emitFile({ type: "asset", fileName: `${font}.LICENSE.txt`, source: readFileSync(here(`./licenses/${font.replace(/\.woff2$/, "")}-OFL.txt`)) });
    },
  };
}

/** `vite build --mode app` (npm run build:app): the same index.html and screens, entered through src/app.ts instead
 *  of src/web.ts (which starts src/demo.ts), into dist-app/ with the renderer, the fonts, site.json and pack/v{schema}/ (the packs of every
 *  rāwī, the app's seed: src/store.ts reads them from inside the app and syncs newer files from the site), madd/v{schema}/ and
 *  stop/v{schema}/ (the signs' and the stops' data of the same pages: src/side_store.ts), for the default page layout at the root and for the other under
 *  its folder, but no page/. Needs web/public/ from `npm run assets`. */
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
      // each layout's site.json, and the āyah indexes of Go to (one per numbering) as it names them
      const folder = (id: string) => (baseOf(id) ? `${baseOf(id).slice(1)}/` : "");
      const sites = Object.fromEntries(LAYOUTS.map((id) => [id, JSON.parse(need(`${folder(id)}site.json`).toString("utf8"))]));
      const wrong = appSiteProblems(sites);
      if (wrong.length) throw new Error(wrong.join("; "));
      for (const id of LAYOUTS)
        for (const f of new Set(["site.json", ...Object.values(sites[id].ayat ?? {}).map((a: any) => a.file as string)]))
          this.emitFile({ type: "asset", fileName: folder(id) + f, source: need(folder(id) + f) });
      // the credit a layout owes its first draft's data (the 16 lines: QUL's)
      for (const id of LAYOUTS) {
        const credit = layoutCredit(JSON.parse(readFileSync(fileURLToPath(new URL(`../data/layout/${id}.json`, import.meta.url)), "utf8")));
        if (credit) this.emitFile({ type: "asset", fileName: `${folder(id)}CREDIT.txt`, source: credit });
      }
      // the verses that give the rulings (src/shawahid.ts), as the root's site.json names them
      const site = sites[LAYOUTS[0]];
      if (site.shawahid) this.emitFile({ type: "asset", fileName: site.shawahid, source: need(site.shawahid) });
      // and the text to search (src/search.ts)
      if (site.search) this.emitFile({ type: "asset", fileName: site.search, source: need(site.search) });
    },
    closeBundle() {
      const out = fileURLToPath(new URL("./dist-app/", import.meta.url));
      for (const id of LAYOUTS) {
        const from = join(pub, baseOf(id)), to = join(out, baseOf(id));
        for (const d of ["pack", "madd", "stop"]) {
          if (!existsSync(join(from, d))) throw new Error(`web/public${baseOf(id)}/${d}/ is missing: run npm run assets first`);
          cpSync(join(from, d), join(to, d), { recursive: true });
        }
        if (readdirSync(to).includes("page")) throw new Error(`dist-app${baseOf(id)}/ must hold no page/`);
      }
    },
  };
}

// harfbuzzjs finds its WASM with new URL("harfbuzz.wasm", import.meta.url): keep it out of the dependency
// pre-bundle so that URL still points next to it. It also uses top-level await, hence es2022.
export default defineConfig(({ command, mode }) => ({
  define: { __FONT_V__: JSON.stringify(fontV), __FONT_IP_V__: JSON.stringify(fontIpV), __SW__: JSON.stringify(command === "build" && mode !== "app" && !SW_OFF) },
  optimizeDeps: { exclude: ["harfbuzzjs"] },
  build: { target: "es2022", ...(mode === "app" ? { outDir: "dist-app" } : { rollupOptions: { input: SITE_PAGES } }) },
  ...(mode === "app" ? { publicDir: false, plugins: [appBuild(), fontLicences()] } : { plugins: [landingPlugin(), decisionsPlugin(), sitePages(), serviceWorker(), fontLicences()] }),
  // (besides web/ itself: the pause signs' tables, src/pause_table.ts and src/pause_print16.ts)
  server: { fs: { strict: true, allow: [".", "../data/layout"] } },
}));
