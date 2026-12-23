// Finds Playwright: PLAYWRIGHT_DIR if set, else the first ~/Hackathons/*/node_modules/playwright. This repo has no
// node_modules of its own. It always opens Playwright's own Chromium, never the Chrome app.
import { existsSync, readdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

function findPlaywright() {
  if (process.env.PLAYWRIGHT_DIR) return process.env.PLAYWRIGHT_DIR;
  const root = join(homedir(), 'Hackathons');
  for (const name of readdirSync(root).sort()) {
    const dir = join(root, name, 'node_modules', 'playwright');
    if (existsSync(join(dir, 'index.mjs'))) return dir;
  }
  throw new Error('Playwright not found: set PLAYWRIGHT_DIR to a node_modules/playwright folder');
}

export const { chromium } = await import(pathToFileURL(join(findPlaywright(), 'index.mjs')).href);
