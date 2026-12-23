/** A corpus worker thread (test/corpus.ts): runs the jobs the main thread sends, one at a time. */
import { parentPort } from "node:worker_threads";
import { runJob, type Job } from "./corpus_units.ts";

parentPort!.on("message", (job: Job) => {
  runJob(job).then((r) => parentPort!.postMessage(r), (e) => { throw e; });
});
