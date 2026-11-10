import { defineConfig } from "@playwright/test";

// Uses the installed Chrome; no browser download.
export default defineConfig({
  testDir: "e2e",
  use: { channel: "chrome", baseURL: process.env.SHOPTALK_URL ?? "http://127.0.0.1:5057" },
});
