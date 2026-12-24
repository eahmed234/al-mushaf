/** The Indo-Pak pause signs' data (data/layout/pause_indopak13.json), in a file of its own: the reader loads it only when they
 *  are chosen (`import()`), and the build names it by its content like every script. */
import type { PauseTable } from "./pausesigns.ts";
import data from "../../data/layout/pause_indopak13.json" with { type: "json" };

export const table: PauseTable = data;
