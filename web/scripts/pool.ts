/** Jobs on worker threads: each thread takes the next job when it has answered the last. */
import { availableParallelism } from "node:os";
import { Worker } from "node:worker_threads";

/** WEB_JOBS, else the cores this process may use, at most 7. */
export const workerCount = (): number => {
  const w = process.env.WEB_JOBS;
  return w !== undefined && w !== "" ? Math.max(0, Math.floor(+w)) : Math.min(7, availableParallelism());
};

/** The answer to every job, in the jobs' order, from `n` threads of the module `file`, which answers a message with a
 *  message. A thread that throws or ends fails the whole. */
export async function onWorkers<Job, Answer>(file: URL, jobs: Job[], n: number): Promise<Answer[]> {
  const answers: Answer[] = new Array(jobs.length);
  if (!jobs.length) return answers;
  const workers = Array.from({ length: Math.min(n, jobs.length) }, () => new Worker(file));
  let next = 0;
  try {
    await new Promise<void>((resolve, reject) => {
      let live = workers.length;
      for (const w of workers) {
        let at = 0;
        const feed = () => {
          if (next < jobs.length) w.postMessage(jobs[(at = next++)]);
          else if (--live === 0) resolve();
        };
        w.on("message", (a: Answer) => { answers[at] = a; feed(); });
        w.on("error", reject);
        w.on("exit", (code) => { if (code !== 0) reject(new Error(`worker ${file.pathname.split("/").pop()} exited with ${code}`)); });
        feed();
      }
    });
  } finally {
    await Promise.all(workers.map((w) => w.terminate()));
  }
  return answers;
}
