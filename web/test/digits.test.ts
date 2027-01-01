/** The number fields in the interface's digits (src/digits.ts), and a page asked for in Go to's search (nav.ts). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { ownDigits } from "../src/digits.ts";
import { arDigits } from "../src/i18n.ts";
import { latinDigits, pageAsked } from "../src/nav.ts";

/** As much of an input as `ownDigits` asks of one: `value` lives on its prototype, as a browser's does. */
class Field extends EventTarget {
  #v = "";
  type = "number";
  placeholder = "1";
  min = "1";
  max = "604";
  get value() { return this.#v; }
  set value(v: string) { this.#v = v; }
  /** What is on the screen. */
  get shown() { return this.#v; }
  /** Typed by hand: past the code's accessor, as a keyboard goes. */
  typed(v: string) { this.#v = v; }
}
const key = (k: string) => Object.assign(new Event("keydown", { cancelable: true }), { key: k });
const field = () => {
  const f = new Field();
  ownDigits(f as unknown as HTMLInputElement, arDigits, latinDigits);
  return f;
};

test("a number field shows the interface's digits, takes either kind typed, and reads as Latin to the code", () => {
  const f = field();
  assert.equal(f.type, "text", "a number field shows Latin digits in every language");
  assert.equal(f.placeholder, "١");
  f.value = "345";
  assert.deepEqual([f.shown, +f.value], ["٣٤٥", 345]);
  for (const typed of ["77", "٧٧"]) {
    f.typed(typed);
    assert.equal(+f.value, 77);
    f.dispatchEvent(new Event("blur"));
    assert.equal(f.shown, "٧٧");
  }
  f.dispatchEvent(key("ArrowUp"));
  assert.equal(f.shown, "٧٨");
  f.value = "604";
  f.dispatchEvent(key("ArrowUp"));
  assert.equal(f.value, "604", "not past the last page");
  // broken: the field as it was, which shows what the code writes and cannot read what an Arabic keyboard types
  const was = new Field();
  was.value = "345";
  assert.equal(was.shown, "345");
  was.typed("٧٧");
  assert.ok(Number.isNaN(+was.value));
});

test("Go to's search reads a page asked for, and not a sūrah's name or an āyah as one", () => {
  const words = ["page", "p.", "صفحة"];
  assert.deepEqual(["page 50", "Page50", "p. 50", "صفحة ٥٠", "999", " ٥٠ "].map((q) => pageAsked(q, words)), [
    { page: 50, named: true }, { page: 50, named: true }, { page: 50, named: true }, { page: 50, named: true }, { page: 999, named: false }, { page: 50, named: false }]);
  for (const q of ["", "kahf 10", "2:255", "ص 3", "pages", "juz 3"]) assert.equal(pageAsked(q, words), null, q);
  // broken: "ص" taken for the word for page would answer for Sūrat Ṣād
  assert.deepEqual(pageAsked("ص 3", [...words, "ص"]), { page: 3, named: true });
});
