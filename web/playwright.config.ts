import { defineConfig, devices } from "@playwright/test";
import { QUIET_ARGS } from "./tests/silent-browser.mjs";

const PORT = Number(process.env.PORT || 3120);
// BASE_URL=https://... runs the same tests against a deployed preview instead of the local static export.
const BASE_URL = process.env.BASE_URL;

// BROWSERS=webkit,firefox npm run e2e runs the same tests in Safari's engine and in Firefox.
const BROWSERS = (process.env.BROWSERS || "chromium").split(",");
const PROJECTS = [
  { name: "chromium", use: { ...devices["Desktop Chrome"] } },
  { name: "webkit", use: { ...devices["Desktop Safari"] } },
  { name: "firefox", use: { ...devices["Desktop Firefox"], launchOptions: { args: QUIET_ARGS, firefoxUserPrefs: { "media.volume_scale": "0.0" } } } },
];

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 120_000,
  retries: 0,
  reporter: [["list"]],
  use: { baseURL: BASE_URL || `http://localhost:${PORT}`, trace: "off", launchOptions: { args: QUIET_ARGS } },
  projects: PROJECTS.filter((p) => BROWSERS.includes(p.name)),
  // Tests the static export (npm run build first), the same files Netlify serves.
  webServer: BASE_URL ? undefined : { command: `node scripts/serve-out.mjs ${PORT}`, url: `http://localhost:${PORT}/`, reuseExistingServer: true },
});
