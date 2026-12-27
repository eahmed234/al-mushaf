/** The 16-line print's pause signs (data/layout/pause_darussalam16.json), in a file of its own: the reader loads it only when
 *  one of its pages is shown with the app's own signs (`import()`; src/pausesigns.ts `usesPrint`). */
import type { PrintSigns } from "./pausesigns.ts";
import data from "../../data/layout/pause_darussalam16.json" with { type: "json" };

export const table: PrintSigns = data;
