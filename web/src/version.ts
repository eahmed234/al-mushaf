/** Which data the reader is looking at: the build stamp the publish step (scripts/site_files.ts `buildStamp`) puts in
 *  the index of the readings, with the version the deploy gave them (scripts/readings_version.ts). A bug report can quote this line. */
import type { DataIndex } from "./readings.ts";

/** Vite's development server: what is true only of a build being worked on is said there alone. */
const DEV = (import.meta as { env?: { DEV?: boolean } }).env?.DEV === true;

export const versionSaid = (index: Pick<DataIndex, "schema" | "build">, dev: boolean): string => {
  const b = index.build;
  if (!b) return dev ? `Readings: v${index.schema}, no build id` : "";   // nothing a report could name
  return `Readings: v${b.version ?? index.schema} · ${b.commit}${dev && b.dirty ? "+local edits" : ""} · built ${b.date}`;
};
export const versionLine = (index: Pick<DataIndex, "schema" | "build">): string => versionSaid(index, DEV);
