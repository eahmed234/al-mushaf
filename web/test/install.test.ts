/** Installing the site from the page (src/install.ts): which way a browser has, what a press and the browser's events do to
 *  the buttons, that all of it is hidden as written in web/landing.html and web/index.html, and that the phone app has none
 *  of it. The browser is a stand-in: a driven one sends no `beforeinstallprompt`. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { basename, join } from "node:path";
import { arabicPage } from "../scripts/landing_html.ts";
import { LANDING_AR } from "../scripts/landing_ar.ts";
import { REPO } from "../scripts/node.ts";
import { AR } from "../src/ar.ts";
import { wayToInstall, wireInstall, type Here, type Way } from "../src/install.ts";
import { importsOf } from "./corpus.ts";

const src = (f: string) => join(REPO, "web/src", f);
const read = (f: string) => readFileSync(join(REPO, "web", f), "utf8");

const SAFARI = "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0";
const DEVICES: { name: string; ios: boolean; userAgent: string; platform: string; touchPoints: number }[] = [
  { name: "iPhone", ios: true, userAgent: `Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) ${SAFARI} Mobile/15E148 Safari/604.1`, platform: "iPhone", touchPoints: 5 },
  { name: "Chrome on an iPhone", ios: true, userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/130.0 Mobile/15E148 Safari/604.1", platform: "iPhone", touchPoints: 5 },
  { name: "iPad as a Mac", ios: true, userAgent: `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ${SAFARI} Safari/605.1.15`, platform: "MacIntel", touchPoints: 5 },
  { name: "Mac", ios: false, userAgent: `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ${SAFARI} Safari/605.1.15`, platform: "MacIntel", touchPoints: 0 },
  { name: "Windows with touch", ios: false, userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0", platform: "Win32", touchPoints: 10 },
  { name: "Android", ios: false, userAgent: "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36", platform: "Linux armv81", touchPoints: 5 },
];

function wayFaults(of: (h: Here) => Way): string[] {
  return DEVICES.flatMap(({ name, ios, ...device }) => [false, true].flatMap((standalone) => [false, true].flatMap((prompted) => {
    const want: Way = standalone ? "none" : prompted ? "prompt" : ios ? "steps" : "none", got = of({ ...device, standalone, prompted });
    return got === want ? [] : [`${name}${standalone ? ", installed" : ""}${prompted ? ", asked" : ""}: ${got}`];
  })));
}

test("the way to install: none once installed, the browser's prompt where it asked, the steps on iPhone and iPad", () => {
  assert.deepEqual(wayFaults(wayToInstall), []);
  // broken input: the steps offered to an installed page
  assert.deepEqual(wayFaults((h) => wayToInstall(h.prompted ? h : { ...h, standalone: false })),
    ["iPhone, installed: steps", "Chrome on an iPhone, installed: steps", "iPad as a Mac, installed: steps"]);
});

/** A page with two buttons, each with its steps, and a block; and the browser it is in. */
function browser(device: (typeof DEVICES)[number], matches = false) {
  const element = (attrs: Record<string, string> = {}) => {
    const on: (() => void)[] = [];
    return {
      hidden: true, attrs,
      getAttribute: (a: string) => attrs[a] ?? null,
      setAttribute: (a: string, v: string) => { attrs[a] = v; },
      removeAttribute: (a: string) => { delete attrs[a]; },
      addEventListener: (_: string, f: () => void) => { on.push(f); },
      click: async () => { for (const f of on) f(); await new Promise((ok) => setImmediate(ok)); },
    };
  };
  const steps = [element(), element()], box = element(), buttons = [element({ "aria-controls": "s0" }), element({ "aria-controls": "s1" })];
  const on: Record<string, (e: unknown) => void> = {};
  const win = {
    document: {
      querySelectorAll: (s: string) => (s === "[data-install]" ? buttons : s === "[data-install-box]" ? [box] : []),
      getElementById: (id: string) => steps[Number(id.slice(1))] ?? null,
    },
    navigator: { userAgent: device.userAgent, platform: device.platform, maxTouchPoints: device.touchPoints },
    matchMedia: () => ({ matches }),
    addEventListener: (type: string, f: (e: unknown) => void) => { on[type] = f; },
  };
  const said = { prevented: 0, prompts: 0, installs: 0 };
  return {
    win: win as unknown as Window, buttons, box, steps, said,
    ask: () => on.beforeinstallprompt?.({ preventDefault: () => { said.prevented++; }, prompt: async () => { said.prompts++; } }),
    installed: () => on.appinstalled?.({}),
    /** which of the block and the buttons show */
    shown: () => [box, ...buttons].map((e) => (e.hidden ? "-" : "+")).join(""),
  };
}

async function wiringFaults(wire: typeof wireInstall): Promise<string[]> {
  const out: string[] = [], want = (ok: boolean, what: string) => { if (!ok) out.push(what); };
  const start = (device: string, matches = false) => {
    const b = browser(DEVICES.find((d) => d.name === device)!, matches);
    wire(b.win, () => { b.said.installs++; });
    return b;
  };
  const a = start("Android");
  want(a.shown() === "---", "shown with no way");
  a.ask();
  want(a.said.prevented === 1, "the browser's own bar is let be");
  want(a.shown() === "+++", "not shown once asked");
  await a.buttons[1].click();
  want(a.said.prompts === 1, "a press does not prompt");
  want(a.shown() === "---", "shown after the prompt is spent");
  a.ask();
  a.installed();
  want(a.shown() === "---", "shown once installed");
  want(a.said.installs === 1, "the install is not told");
  const i = start("iPhone"), open = () => i.steps.map((s) => (s.hidden ? "-" : "+")).join("") + i.buttons.map((b) => b.attrs["aria-expanded"]).join();
  want(i.shown() === "+++" && open() === "--false,false", "iPhone: not shown, shut");
  await i.buttons[0].click();
  want(open() === "+-true,false", "iPhone: a press does not show its steps");
  await i.buttons[0].click();
  want(open() === "--false,false", "iPhone: a second press does not hide them");
  await i.buttons[0].click();
  i.installed();
  want(i.shown() === "---" && i.steps.every((s) => s.hidden), "iPhone: steps left once installed");
  const s = start("iPhone", true);
  want(s.shown() === "---", "shown in the installed site");
  return out;
}

test("a press prompts or shows the steps, and the buttons go once there is nothing to do", async () => {
  assert.deepEqual(await wiringFaults(wireInstall), []);
  // broken input: a wiring that tells nobody of the install, so that the front page would have no worker
  assert.deepEqual(await wiringFaults((w) => wireInstall(w)), ["the install is not told"]);
  // an old browser says nothing and shows nothing
  const old = browser(DEVICES[0]);
  assert.doesNotThrow(() => wireInstall({ ...old.win, matchMedia: undefined } as unknown as Window));
  assert.equal(old.shown(), "---");
});

const STEPS = "Press Share, then Add to Home Screen.", SOON = "Apps for iPhone and Android are coming soon.";
/** What of the install markup would show with no script, or leads nowhere. */
function markupFaults(page: string, buttons: number, steps = STEPS): string[] {
  const tags = [...page.matchAll(/<(\w+)((?:\s+[^\s"'>=/]+(?:="[^"]*")?)*)\s*\/?>([^<]*)/g)]
    .map((m) => ({ tag: m[1], said: m[3].trim(), at: new Map([...m[2].matchAll(/([^\s"'>=/]+)(?:="([^"]*)")?/g)].map((a) => [a[1], a[2] ?? ""])) }));
  const mine = tags.filter((t) => t.at.has("data-install")), lines = tags.filter((t) => t.at.has("data-install-steps"));
  return [
    ...(mine.length === buttons && lines.length === buttons ? [] : [`${mine.length} buttons, ${lines.length} lines of steps`]),
    ...tags.filter((t) => ["data-install", "data-install-steps", "data-install-box"].some((a) => t.at.has(a)) && !t.at.has("hidden"))
      .map((t) => `${t.tag} shows as written`),
    ...mine.filter((b) => !lines.some((l) => l.at.get("id") === b.at.get("aria-controls"))).map((b) => `a button opens no steps: ${b.at.get("aria-controls")}`),
    ...lines.filter((l) => l.said !== steps).map((l) => `the steps say: ${l.said}`),
  ];
}
const soonFaults = (page: string, said: string) => (page.includes(`<p class="soon">${said}</p>`) ? [] : ["no line of the apps to come"]);

test("with no script no install button shows, and the front page says the apps are to come, in both languages", () => {
  const front = read("landing.html"), app = read("index.html"), ar = arabicPage(front);
  assert.deepEqual([...markupFaults(front, 2), ...soonFaults(front, SOON)], []);
  assert.deepEqual([...markupFaults(ar, 2, LANDING_AR[STEPS]), ...soonFaults(ar, LANDING_AR[SOON])], []);
  assert.deepEqual(markupFaults(app, 1), []);
  assert.match(app, /<div id="install-row" data-install-box hidden>/);
  assert.equal(AR[STEPS], LANDING_AR[STEPS], "one sentence in all three places");
  // broken inputs: a button written without `hidden`, one that opens nothing, the line gone
  assert.deepEqual(markupFaults(front.replace(" data-install hidden", " data-install"), 2), ["button shows as written"]);
  assert.deepEqual(markupFaults(app.replace('aria-controls="install-steps"', 'aria-controls="steps"'), 1), ["a button opens no steps: steps"]);
  assert.deepEqual(soonFaults(front.replace(SOON, ""), SOON), ["no line of the apps to come"]);
  // (`.cta` is a flex box, which would undo `hidden`)
  const undone = (css: string) => !css.includes(".cta[hidden]{display:none}");
  const css = read("src/landing.css");
  assert.ok(!undone(css) && undone(css.replace(".cta[hidden]{display:none}", "")));
});

test("the phone app has none of it, and the front page takes it for the two small files alone", () => {
  const reached = (entry: string) => importsOf([src(entry)]).map((f) => basename(f));
  const app = reached("app.ts");
  assert.ok(app.includes("reader.ts"), "the walk follows the app into the reader");
  assert.ok(!app.includes("install.ts"), "the app reaches install.ts");
  // broken input: the site's entry, which does
  assert.ok(reached("web.ts").includes("install.ts"));
  assert.deepEqual([reached("install.ts"), reached("sw.register.ts")], [["install.ts"], ["sw.register.ts"]]);
  // the front page has the worker only after an install, and in the web build alone
  const only = (s: string) => /wireInstall\(window, \(\) => \{ if \(__SW__\) registerWorker\(\); \}\);/.test(s) && s.match(/registerWorker\(/g)!.length === 1;
  const landing = read("src/landing.ts");
  assert.ok(only(landing));
  assert.ok(!only(landing.replace("if (__SW__) registerWorker();", "registerWorker();")), "broken input: under vite dev too");
  assert.ok(!only(`${landing}registerWorker();\n`), "broken input: at every visit");
});
