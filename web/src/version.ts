/** Which data the reader is looking at: the build stamp the publish step (scripts/site_files.ts `buildStamp`) puts in
 *  the pack index. A bug report can quote this line. */
import type { PackIndex } from "./pack.ts";

export const versionLine = (index: Pick<PackIndex, "schema" | "build">): string => {
  const b = index.build;
  if (!b) return `Readings: pack v${index.schema}, no build id`;
  return `Readings: pack v${index.schema} · ${b.commit}${b.dirty ? "+local edits" : ""} · built ${b.date}`;
};
