import { defineConfig } from "vite";

// harfbuzzjs finds its WASM with new URL("harfbuzz.wasm", import.meta.url): keep it out of the dependency
// pre-bundle so that URL still points next to it. It also uses top-level await, hence es2022.
export default defineConfig({
  optimizeDeps: { exclude: ["harfbuzzjs"] },
  build: { target: "es2022" },
  server: { fs: { strict: true } },
});
