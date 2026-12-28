/** Loaded before every test file by `npm test` (scripts/test.ts): test/budget.ts, on. `WEB_TEST_LIMIT`: another limit, for its own test. */
import { hold, LIMIT } from "./budget.ts";
hold(undefined, +(process.env.WEB_TEST_LIMIT ?? LIMIT));
