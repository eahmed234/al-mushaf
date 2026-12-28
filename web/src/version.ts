/** Which data the reader is looking at: the build stamp the publish step (scripts/site_files.ts `buildStamp`) puts in
 *  the index of the readings, with the version the deploy gave them (scripts/readings_version.ts). A bug report can quote this line. */
import type { DataIndex } from "./readings.ts";

export const versionLine = (index: Pick<DataIndex, "schema" | "build">): string => {
  const b = index.build;
  if (!b) return `Readings: v${index.schema}, no build id`;
  return `Readings: v${b.version ?? index.schema} · ${b.commit}${b.dirty ? "+local edits" : ""} · built ${b.date}`;
};
