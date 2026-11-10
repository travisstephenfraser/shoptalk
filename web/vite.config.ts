/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

// The backend serves only "/" (index.html) and "/assets/**": every other output lives in assets/.
export default defineConfig({
  plugins: [svelte()],
  server: { fs: { allow: [".."] } }, // tests read ../tests/fixtures/web
  // assetsInlineLimit 0: the worklet must be a real file under /assets (CSP default-src self blocks data: URLs)
  build: { outDir: "dist", assetsDir: "assets", emptyOutDir: true, assetsInlineLimit: 0 },
  resolve: process.env.VITEST ? { conditions: ["browser"] } : undefined,
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.ts"],
    css: true, // so `?raw` CSS imports carry their text
  },
});
