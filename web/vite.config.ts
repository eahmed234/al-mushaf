import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, resolve } from "node:path";
import { defineConfig, transformWithEsbuild, type Connect, type Plugin } from "vite";
import { fileOf, shellOf } from "./src/sw.ts";
import { landingPlugin } from "./scripts/landing_html.ts";
import { decisionsPlugin } from "./scripts/decisions_html.ts";
import { APP_FIELDS, appSiteProblems, baseOf, copyHeaders, copySeed, layoutCredit, LAYOUTS, notFoundPage, pickFields, preloads, robots, scriptHashes, securityHeaders, sitemap } from "./scripts/site_files.ts";

const pub = fileURLToPath(new URL("./public/", import.meta.url));
/** The font is requested as `hb-madina.otf?v={this}` (src/reader/book.ts), so that _headers may let a browser keep it for good: a
 *  new font is a new URL. */
const versionOf = (font: string) => (existsSync(join(pub, font)) ? createHash("sha256").update(readFileSync(join(pub, font))).digest("hex").slice(0, 12) : "none");
const fontV = versionOf("hb-madina.otf");
/** The same for the IndoPak script's font, `indopak.otf?v={this}`. */
const fontIpV = versionOf("indopak.otf");

/** The service worker's kill switch (docs/deploy.md): `true`, and the next deploy's sw.js removes every installed
 *  worker and its caches; the page registers none. */
export const SW_OFF = false;

/** The site's pages (docs/design.md) and the source of each: the landing page at /, the app at /read/, about the muṣḥaf at
 *  /about/, what is kept of a reader at /privacy/, those three in Arabic under /ar/ (made of the same sources:
 *  scripts/landing_html.ts), and where the books differ, unlisted, at /decisions/. The sources keep their names; the build writes each to its address. The app build (--mode app) has index.html alone and none of this. */
const PAGES: Readonly<Record<string, string>> = { "/": "landing.html", "/read/": "index.html", "/about/": "about.html", "/ar/": "landing.ar.html", "/ar/about/": "about.ar.html", "/privacy/": "privacy.html", "/ar/privacy/": "privacy.ar.html", "/decisions/": "decisions.html" };
const SITE_PAGES = Object.fromEntries(Object.values(PAGES).map((f) => [f.replace(".html", ""), fileURLToPath(new URL(`./${f}`, import.meta.url))]));

/** What an address of `vite dev` (the sources, `dev`) or `vite preview` (the built site) stands for: /read is sent on to
 *  /read/, and so /about and /decisions; under dev each page's address is its source. Null: as it is. */
export function siteAddress(url: string, dev: boolean): { to: string } | { as: string } | null {
  const q = url.indexOf("?"), path = q < 0 ? url : url.slice(0, q), query = q < 0 ? "" : url.slice(q);
  if (Object.hasOwn(PAGES, `${path}/`)) return { to: `${path}/${query}` };
  // (`?html-proxy`: Vite's own requests for what a page holds inline)
  if (!dev || /[?&]html-proxy\b/.test(query)) return null;
  const at = path.replace(/\/index\.html$/, "/");
  return Object.hasOwn(PAGES, at) ? { as: `/${PAGES[at]}${query}` } : null;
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
    enforce: "pre",
    configureServer(s) { s.middlewares.use(serve(true)); },
    configurePreviewServer(s) { s.middlewares.use(serve(false)); },
    generateBundle: {
      order: "post",   // (after Vite has made the pages of the sources)
      handler(_, bundle) {
        const pages = Object.entries(PAGES).map(([at, source]) => [at, bundle[source]] as const);
        if (pages.some(([, p]) => !p)) this.error(`the site build has not all its pages, ${Object.values(PAGES).join(", ")}`);
        for (const [at, page] of pages) page.fileName = fileOf(at).slice(1);
      },
    },
  };
}

/** The pages a search engine is told of: every page but the unlisted one. */
export const listed = (): string[] => Object.keys(PAGES).filter((p) => p !== "/decisions/");

/** What the web build adds beside the pages (scripts/site_files.ts): the sitemap and robots.txt; on /read/, what it needs
 *  first; on the headers, the policy with the hashes of the scripts written out in the pages just made; and the 404 page with
 *  the site's face. */
function siteFiles(): Plugin {
  let out = "";
  return {
    name: "al-mushaf-site",
    apply: "build",
    configResolved(c) { out = resolve(c.root, c.build.outDir); },
    transformIndexHtml: {
      order: "post",
      handler: (_, ctx) => (ctx.bundle && /(^|[\\/])index\.html$/.test(ctx.filename)
        ? preloads(Object.keys(ctx.bundle), fontV).map((href) => ({ tag: "link", attrs: { rel: "preload", as: "fetch", crossorigin: true, href }, injectTo: "head" as const }))
        : undefined),
    },
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "sitemap.xml", source: sitemap(listed()) });
      this.emitFile({ type: "asset", fileName: "robots.txt", source: robots() });
    },
    closeBundle() {
      if (!existsSync(join(out, "index.html"))) return;   // the build failed
      const files = readdirSync(out, { recursive: true, encoding: "utf8" }).map((f) => f.split("\\").join("/"));
      const scripts = files.filter((f) => f.endsWith(".html")).sort().flatMap((f) => scriptHashes(readFileSync(join(out, f), "utf8")));
      const headers = join(out, "_headers");
      writeFileSync(headers, `${existsSync(headers) ? readFileSync(headers, "utf8") : ""}${securityHeaders(scripts)}${copyHeaders()}`);
      const face = files.find((f) => /^assets\/commissioner-[\w-]+\.woff2$/.test(f));
      writeFileSync(join(out, "404.html"), notFoundPage(face ? `/${face}` : null));
    },
  };
}

/** The layouts' data as a bundle carries it: the fields the app reads (scripts/site_files.ts `APP_FIELDS`). */
function appFields(): Plugin {
  return {
    name: "al-mushaf-fields",
    enforce: "pre",
    transform(code, id) {
      const fields = APP_FIELDS[/[\\/]data[\\/]layout[\\/]([\w.]+\.json)$/.exec(id)?.[1] ?? ""];
      return fields ? { code: pickFields(code, fields), map: null } : null;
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
      // assets and the font carry their hash in their URL; the rest (the pages among it) is hashed by its bytes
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

/** The licences that go with every copy, by the path each is published under (src/credits.ts links to them): the app's own faces'
 *  (src/tokens.css: src/fonts/, which Vite puts in assets/ under hashed names, so the worker's shell holds them;
 *  web/licenses/{name}-OFL.txt as {name}.woff2.LICENSE.txt at the root, as hb-madina.otf's is beside it; a face's bold,
 *  {name}-bold.woff2, has its {name}'s text), the code's that is
 *  not ours (web/licenses/{name}.txt under licenses/), and our own. A font with no licence fails the build. */
export function licenceFiles(): Map<string, string> {
  const here = (f: string) => fileURLToPath(new URL(f, import.meta.url));
  const out = new Map([["licenses/wujuh.txt", here("../LICENSE")]]);
  for (const font of readdirSync(here("./src/fonts/")).sort()) out.set(`${font}.LICENSE.txt`, here(`./licenses/${font.replace(/(-bold)?\.woff2$/, "")}-OFL.txt`));
  for (const f of readdirSync(here("./licenses/")).sort()) if (!f.endsWith("-OFL.txt")) out.set(`licenses/${f}`, here(`./licenses/${f}`));
  return out;
}
export function licences(): Plugin {
  return {
    name: "al-mushaf-licences",
    generateBundle() { for (const [fileName, from] of licenceFiles()) this.emitFile({ type: "asset", fileName, source: readFileSync(from) }); },
    configureServer(s) {
      s.middlewares.use((req, res, next) => {
        const from = licenceFiles().get((req.url ?? "").slice(1));
        if (!from) { next(); return; }
        res.setHeader("content-type", "text/plain; charset=utf-8");
        res.end(readFileSync(from));
      });
    },
  };
}

/** `vite build --mode app` (npm run build:app): the same index.html and screens, entered through src/app.ts instead of
 *  src/web.ts (which starts src/reader.ts), into dist-app/ with the renderer, the fonts, data/v{schema}/ (the readings of the twenty in
 *  every page layout, the app's seed: src/store.ts reads them from inside the app and syncs newer files from the site; not
 *  data/v{schema}-ways/, which the app reads from the site), and
 *  site.json with its āyah indexes for the default page layout at the root and for each other under its folder. Needs
 *  web/public/ from `npm run assets`. */
function appBuild(): Plugin {
  return {
    name: "al-mushaf-app",
    apply: "build",
    // the app's entry, and none of the site's install tags (the manifest and icons are not in the app)
    transformIndexHtml: { order: "pre", handler: (html) => html.replace('src="/src/web.ts"', 'src="/src/app.ts"')
      .replace(/^[ \t]*<(?:link rel="(?:manifest|icon|apple-touch-icon)"|meta name="(?:apple-)?mobile-web-app-[a-z-]+")[^>]*>\r?\n/gm, "")
      // (nor what a search engine and a link's preview are told)
      .replace(/^[ \t]*<!--preview-->[\s\S]*?<!--\/preview-->\r?\n/m, "") },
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
    },
    closeBundle() {
      copySeed(pub, fileURLToPath(new URL("./dist-app/", import.meta.url)));
    },
  };
}

// harfbuzzjs finds its WASM with new URL("harfbuzz.wasm", import.meta.url): keep it out of the dependency
// pre-bundle so that URL still points next to it. It also uses top-level await, hence es2022.
export default defineConfig(({ command, mode }) => ({
  define: { __FONT_V__: JSON.stringify(fontV), __FONT_IP_V__: JSON.stringify(fontIpV), __SW__: JSON.stringify(command === "build" && mode !== "app" && !SW_OFF) },
  optimizeDeps: { exclude: ["harfbuzzjs"] },
  build: { target: "es2022", ...(mode === "app" ? { outDir: "dist-app" } : { rollupOptions: { input: SITE_PAGES } }) },
  ...(mode === "app" ? { publicDir: false, plugins: [appBuild(), appFields(), licences()] } : { plugins: [appFields(), sitePages(), landingPlugin(), decisionsPlugin(), siteFiles(), serviceWorker(), licences()] }),
  // (besides web/ itself: the pause signs' tables, src/pause_table.ts and src/pause_print16.ts)
  server: { fs: { strict: true, allow: [".", "../data/layout"] } },
}));
