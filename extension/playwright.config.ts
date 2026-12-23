import { defineConfig } from "@playwright/test";

// Loads the built extension (npm run build → dist/) into Chromium. See tests/extension.spec.ts.
export default defineConfig({
  testDir: "tests",
  timeout: 180_000,
  retries: 0,
  workers: 1,
  reporter: [["list"]],
});
