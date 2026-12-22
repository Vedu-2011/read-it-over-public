import { defineConfig, devices } from "@playwright/test";

const PORT = Number(process.env.PORT || 3120);
// BASE_URL=https://... runs the same tests against a deployed preview instead of the local static export.
const BASE_URL = process.env.BASE_URL;

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 120_000,
  retries: 0,
  reporter: [["list"]],
  use: { baseURL: BASE_URL || `http://localhost:${PORT}`, trace: "off" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // Tests the static export (npm run build first), the same files Netlify serves.
  webServer: BASE_URL ? undefined : { command: `node scripts/serve-out.mjs ${PORT}`, url: `http://localhost:${PORT}/`, reuseExistingServer: true },
});
