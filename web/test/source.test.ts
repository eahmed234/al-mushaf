/** Where the reader gets the readings (src/source.ts) and how it asks for them (src/readings.ts `Readings`): one index for every
 *  layout, each file once, and a failed download said and asked for again. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { DATA_SCHEMA, Readings, type DataIndex, type ReadFile } from "../src/readings.ts";
import { openSource, useSource, webSource } from "../src/source.ts";
import { LoadError } from "../src/load.ts";
import { publishedFile, publishedIndex } from "../scripts/node.ts";

const json = (v: unknown) => new Response(JSON.stringify(v), { headers: { "content-type": "application/json" } });
/** `run` with `fetch` answered by `answer`; the addresses asked for. */
async function online(answer: (url: string) => Response, run: () => Promise<unknown>): Promise<string[]> {
  const asked: string[] = [], real = globalThis.fetch;
  globalThis.fetch = (async (url: string) => { asked.push(String(url)); return answer(String(url)); }) as typeof fetch;
  try { await run(); } finally { globalThis.fetch = real; }
  return asked;
}

test("the site's index and files are read from its one folder; an index of another schema is refused", async () => {
  const asked = await online(() => json({ schema: DATA_SCHEMA }), async () => { await (await webSource()).json("more/x.json"); });
  assert.deepEqual(asked, ["/data/v6/index.json", "/data/v6/more/x.json"]);
  await online(() => json({ schema: DATA_SCHEMA + 1 }), () => assert.rejects(webSource(), (e: unknown) => e instanceof LoadError && e.kind === "bad" && /schema 7/.test(e.message)));
});

test("the app's entry says where the readings are, and the reader asks there", async () => {
  const mine = { index: {} as DataIndex, json: (async () => null) as ReadFile };
  useSource(async () => mine);
  try { assert.equal(await openSource(), mine); } finally { useSource(webSource); }
});

const index = publishedIndex(), skip = !index && "nothing published (npm run assets)";
/** The published files, those whose name `down` matches failing. */
function served() {
  const net = { down: null as RegExp | null, asked: [] as string[] };
  const read: ReadFile = async <T>(file: string) => {
    net.asked.push(file);
    if (net.down?.test(file)) throw new Error(`${file}: HTTP 503`);
    return publishedFile<T>(file);
  };
  return { net, read };
}

test("a page is the layout's pages file and the words' (its stops their own); each file asked for once, whoever's page it is", { skip }, async () => {
  for (const layout of Object.keys(index!.layouts)) {
    const { net, read } = served(), r = new Readings(index!, layout, read), page = r.span[0] + 1;
    const got = await r.page("warsh", page);
    assert.ok(got && Object.keys(got.side.places).length > 0, layout);
    assert.deepEqual(net.asked.map((f) => f.split("/")[0]), ["pages", "text"], layout);
    assert.equal(await r.page("warsh", page), got, "the same page is the same object");
    await r.page("hafs", page);
    assert.equal(net.asked.length, 2, "another rāwī's page needs no other file");
    await r.stops(got.pack);
    assert.deepEqual(net.asked.slice(2).map((f) => f.split("/")[0]), ["stop"]);
    assert.equal(await r.page("warsh", r.span[1] + 1), null, "past the last page");
  }
});

test("a page whose words are in two files asks for both", { skip }, async () => {
  const { net, read } = served(), r = new Readings(index!, "indopak13", read);
  let two = 0;
  for (let p = r.span[0]; !two && p <= r.span[1]; p++) if ((await r.filesOf(p)).length === 2) two = p;
  assert.ok(two);
  net.asked.length = 0;
  assert.ok(await r.pack("warsh", two));
  assert.deepEqual(net.asked, await r.filesOf(two));
});

test("a failed download is thrown, forgotten and tried again: the pages, the words, the stops, the options", { skip }, async () => {
  for (const [kind, ask] of [
    ["pages", (r: Readings) => r.pack("warsh", 3)], ["text", (r: Readings) => r.pack("warsh", 3)],
    ["stop", async (r: Readings) => r.stops((await r.pack("warsh", 3))!)], ["options", (r: Readings) => r.catalogue("warsh")],
  ] as const) {
    const { net, read } = served(), r = new Readings(index!, "madinah15", read);
    net.down = new RegExp(`^${kind}/`);
    await assert.rejects(ask(r), /HTTP 503/, kind);
    await assert.rejects(ask(r), /HTTP 503/, `${kind}, asked again`);
    net.down = null;
    assert.ok(await ask(r), kind);
    assert.equal(net.asked.filter((f) => f.startsWith(`${kind}/`)).length, 3, kind);
  }
});
