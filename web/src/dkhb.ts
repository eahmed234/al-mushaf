/**
 * TRIAL, off by default: DigitalKhatt's own HarfBuzz WebAssembly build as the shaping engine.
 *
 * The binary is digitalkhatt-js's `apps/site-angular/src/assets/hb.wasm` at commit be4e771 (tools/sources.tsv
 * `digitalkhatt-hb-wasm`, stored in sources/digitalkhatt/hbwasm-be4e771/; trial: build/print_sheets/justify/dk_hb/).
 * DigitalKhatt's site loads it through the npm `harfbuzzjs` 0.4.5 glue (hbmedina/harfbuzz.ts `loadHarfbuzz`), which is
 * not in DigitalKhatt's repository and was not fetched. This module is our own loader instead: the module imports
 * only five Emscripten runtime functions (exit, abort, a timer, heap growth, keepalive), supplied below; it has no file
 * or network import at all.
 *
 * The call is DigitalKhatt's `renderLine` (hbmedina/page_view.ts): a buffer set to RTL, script Arab, language "ar",
 * cluster level 1 (MONOTONE_CHARACTERS), UTF-16 text, `hb_shape` with features as 16-byte {tag, value, start, end}
 * records (hbmedina/harfbuzz.ts `createFeatures`, end −1 for the whole text). Only shaping goes through this engine;
 * glyph outlines, advances and the cmap stay on the stock harfbuzzjs font (font data, not shaping).
 */
import type { FeatureRange, Glyph } from "./shape.ts";

/** A shaping engine other than the stock harfbuzzjs one: code points in, glyphs with code-point clusters out. */
export interface ShapeEngine {
  readonly version: string;
  shape(cps: readonly number[], features?: readonly FeatureRange[]): Glyph[];
}

interface DkExports {
  memory: WebAssembly.Memory;
  __wasm_call_ctors(): void;
  malloc(n: number): number;
  free(p: number): void;
  hb_blob_create(data: number, len: number, mode: number, user: number, destroy: number): number;
  hb_blob_destroy(p: number): void;
  hb_face_create(blob: number, index: number): number;
  hb_face_destroy(p: number): void;
  hb_font_create(face: number): number;
  hb_buffer_create(): number;
  hb_buffer_destroy(p: number): void;
  hb_buffer_add_utf16(buf: number, text: number, len: number, offset: number, itemLen: number): void;
  hb_buffer_set_direction(buf: number, d: number): void;
  hb_buffer_set_script(buf: number, s: number): void;
  hb_buffer_set_language(buf: number, l: number): void;
  hb_buffer_set_cluster_level(buf: number, l: number): void;
  hb_buffer_get_length(buf: number): number;
  hb_buffer_get_glyph_infos(buf: number, len: number): number;
  hb_buffer_get_glyph_positions(buf: number, len: number): number;
  hb_script_from_string(s: number, len: number): number;
  hb_language_from_string(s: number, len: number): number;
  hb_shape(font: number, buf: number, feats: number, n: number): void;
  hb_version_string(): number;
}

const HB_MEMORY_MODE_DUPLICATE = 0;
const HB_DIRECTION_RTL = 5;

function tag(s: string): number {
  return ((s.charCodeAt(0) & 0xff) << 24 | (s.charCodeAt(1) & 0xff) << 16 | (s.charCodeAt(2) & 0xff) << 8 | (s.charCodeAt(3) & 0xff)) >>> 0;
}

export class DkHarfBuzz implements ShapeEngine {
  readonly version: string;
  private x: DkExports;
  private font: number;
  private arab: number;
  private ar: number;

  private constructor(x: DkExports, fontBytes: Uint8Array) {
    this.x = x;
    x.__wasm_call_ctors();
    const p = x.malloc(fontBytes.byteLength);
    new Uint8Array(x.memory.buffer).set(fontBytes, p);
    const blob = x.hb_blob_create(p, fontBytes.byteLength, HB_MEMORY_MODE_DUPLICATE, 0, 0);
    x.free(p);
    const face = x.hb_face_create(blob, 0);
    this.font = x.hb_font_create(face);
    x.hb_face_destroy(face);
    x.hb_blob_destroy(blob);
    this.arab = this.withAscii("Arab", (s, n) => x.hb_script_from_string(s, n));
    this.ar = this.withAscii("ar", (s, n) => x.hb_language_from_string(s, n));
    const v = x.hb_version_string();
    const mem = new Uint8Array(x.memory.buffer);
    let e = v;
    while (mem[e]) e++;
    this.version = new TextDecoder().decode(mem.subarray(v, e));
  }

  /** Instantiate the module (bytes of hb.wasm) with our five runtime imports, and load the font. */
  static async load(wasm: Uint8Array | ArrayBuffer, fontBytes: Uint8Array): Promise<DkHarfBuzz> {
    let memory: WebAssembly.Memory | undefined;
    const fail = (what: string) => () => { throw new Error(`DigitalKhatt hb.wasm: ${what}`); };
    const imports = {
      wasi_snapshot_preview1: { proc_exit: fail("proc_exit") },
      env: {
        _emscripten_runtime_keepalive_clear: () => {},
        _abort_js: fail("abort"),
        _setitimer_js: fail("setitimer"),
        // Emscripten's growth: grow to at least `size` bytes, in 64 KiB pages; 1 on success, 0 on failure
        emscripten_resize_heap: (size: number) => {
          const m = memory!;
          const need = Math.ceil((size >>> 0) / 65536) - m.buffer.byteLength / 65536;
          try { if (need > 0) m.grow(need); return 1; } catch { return 0; }
        },
      },
    };
    const module = await WebAssembly.compile(wasm instanceof Uint8Array ? new Uint8Array(wasm) : wasm);
    const instance = await WebAssembly.instantiate(module, imports);
    const x = instance.exports as unknown as DkExports;
    memory = x.memory;
    return new DkHarfBuzz(x, fontBytes);
  }

  private withAscii<T>(s: string, f: (p: number, n: number) => T): T {
    const p = this.x.malloc(s.length + 1);
    const m = new Uint8Array(this.x.memory.buffer);
    for (let i = 0; i < s.length; i++) m[p + i] = s.charCodeAt(i);
    m[p + s.length] = 0;
    const r = f(p, s.length);
    this.x.free(p);
    return r;
  }

  shape(cps: readonly number[], features?: readonly FeatureRange[]): Glyph[] {
    const x = this.x;
    const text = String.fromCodePoint(...cps);
    // UTF-16 index → code-point index (all of the Qurʾān's text is in the BMP, but stay exact)
    const cpAt: number[] = [];
    for (let i = 0, k = 0; i < cps.length; i++) { cpAt[k++] = i; if (cps[i] > 0xffff) cpAt[k++] = i; }
    const tp = x.malloc(text.length * 2);
    const nf = features?.length ?? 0;
    const fp = nf ? x.malloc(16 * nf) : 0;
    const u16 = new Uint16Array(x.memory.buffer, tp, text.length);
    for (let i = 0; i < text.length; i++) u16[i] = text.charCodeAt(i);
    if (nf) {
      const u32 = new Uint32Array(x.memory.buffer, fp, 4 * nf);
      features!.forEach((f, i) => {
        u32[4 * i] = tag(f.tag);
        u32[4 * i + 1] = f.value >>> 0;
        u32[4 * i + 2] = (f.start ?? 0) >>> 0;
        u32[4 * i + 3] = (f.end ?? 0xffffffff) >>> 0;
      });
    }
    const buf = x.hb_buffer_create();
    x.hb_buffer_set_direction(buf, HB_DIRECTION_RTL);
    x.hb_buffer_set_language(buf, this.ar);
    x.hb_buffer_set_script(buf, this.arab);
    x.hb_buffer_set_cluster_level(buf, 1);
    x.hb_buffer_add_utf16(buf, tp, text.length, 0, text.length);
    x.hb_shape(this.font, buf, fp, nf);
    const n = x.hb_buffer_get_length(buf);
    const ip = x.hb_buffer_get_glyph_infos(buf, 0) >>> 2;
    const pp = x.hb_buffer_get_glyph_positions(buf, 0) >>> 2;
    const iu = new Uint32Array(x.memory.buffer), pi = new Int32Array(x.memory.buffer);
    const out: Glyph[] = [];
    for (let i = 0; i < n; i++) {
      out.push({ g: iu[ip + 5 * i], cl: cpAt[iu[ip + 5 * i + 2]] ?? cps.length, ax: pi[pp + 5 * i], dx: pi[pp + 5 * i + 2], dy: pi[pp + 5 * i + 3] });
    }
    x.hb_buffer_destroy(buf);
    x.free(tp);
    if (fp) x.free(fp);
    return out;
  }
}
