import { defineConfig, devices } from "@playwright/test";

const PORT = Number(process.env.PORT || 3120);

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 120_000,
  retries: 0,
  reporter: [["list"]],
  use: { baseURL: `http://localhost:${PORT}`, trace: "off" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // Tests the static export (npm run build first), the same files Netlify serves.
  webServer: { command: `node scripts/serve-out.mjs ${PORT}`, url: `http://localhost:${PORT}/`, reuseExistingServer: true },
});
