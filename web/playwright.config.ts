import { defineConfig } from "@playwright/test";

// Browser acceptance against the built front end (pnpm --dir web build first), served by the
// test-only app (app/testing_app.py: the real routes over fake Jev, Claude and Whisper and a seeded
// board). Uses the installed Google Chrome; no browser download. The microphone is Chrome's fake
// device, so the voice path runs end to end without a person or a real mic.
//
//   pnpm --dir web build && pnpm --dir web e2e
//
// One worker: the backend runs one operation at a time. Each viewport gets its own pair of servers
// (team, session), so one viewport's board writes never change what the other sees.
const server = (mode: "team" | "session", port: number) => ({
  command: `uv run --locked python -m app.testing_app --mode ${mode} --port ${port}`,
  cwd: "..",
  url: `http://127.0.0.1:${port}/`,
  reuseExistingServer: false,
  timeout: 60_000,
  stdout: "ignore" as const,
});

const chrome = {
  channel: "chrome",
  permissions: ["microphone"],
  launchOptions: { args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"] },
};

export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results/output",
  workers: 1,
  fullyParallel: false,
  retries: 0,
  reporter: [["list"]],
  use: { ...chrome, trace: "off", screenshot: "off" },
  projects: [
    { name: "390x844", use: { ...chrome, viewport: { width: 390, height: 844 } } },
    { name: "360x740", use: { ...chrome, viewport: { width: 360, height: 740 } } },
    { name: "1180x820", use: { ...chrome, viewport: { width: 1180, height: 820 } } },
  ],
  // Ports per viewport: e2e/helpers.ts PORTS.
  webServer: [server("team", 5058), server("session", 5059), server("team", 5062), server("session", 5063), server("team", 5064), server("session", 5065)],
});
