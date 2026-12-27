// The release key: where it is and its passwords come from four environment variables and are written nowhere. The
// passwords reach the two signing tools by the variables' names (`env:`), never on a command line, and Gradle never.
import { existsSync } from "node:fs";

export const KEY_VARIABLES = ["WUJUH_KEYSTORE", "WUJUH_KEYSTORE_PASSWORD", "WUJUH_KEY_ALIAS", "WUJUH_KEY_PASSWORD"];

/** The four values. The messages name variables and never say a value. */
export function keyFromEnv(env, exists = existsSync) {
  const missing = KEY_VARIABLES.filter((k) => !env[k]);
  if (missing.length) throw new Error(`release: not set: ${missing.join(", ")} (mobile/README.md, "A release build")`);
  if (!exists(env.WUJUH_KEYSTORE)) throw new Error("release: WUJUH_KEYSTORE names no file");
  return Object.fromEntries(KEY_VARIABLES.map((k) => [k, env[k]]));
}

/** A signing tool's output with each of the four values replaced by its variable's name. */
export function redact(text, key) {
  for (const [name, value] of Object.entries(key).sort((a, b) => b[1].length - a[1].length)) text = text.replaceAll(value, () => `<${name}>`);
  return text;
}

export const apkSignArgs = (key, from, to) => ["sign", "--ks", key.WUJUH_KEYSTORE, "--ks-key-alias", key.WUJUH_KEY_ALIAS,
  "--ks-pass", "env:WUJUH_KEYSTORE_PASSWORD", "--key-pass", "env:WUJUH_KEY_PASSWORD", "--v4-signing-enabled", "false", "--out", to, from];
export const aabSignArgs = (key, from, to) => ["-keystore", key.WUJUH_KEYSTORE, "-storepass:env", "WUJUH_KEYSTORE_PASSWORD",
  "-keypass:env", "WUJUH_KEY_PASSWORD", "-signedjar", to, from, key.WUJUH_KEY_ALIAS];
