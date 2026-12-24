import { expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { test } from "./helpers";

// Lists what VoiceOver's rotor would offer (headings, landmarks, links, form controls, math), in document order,
// from Chromium's accessibility tree. This is NOT VoiceOver itself: it checks the tree VoiceOver reads from.
type AXNode = { nodeId: string; role?: { value: string }; name?: { value: string }; ignored?: boolean; childIds?: string[]; properties?: { name: string; value: { value: unknown } }[] };

const ROTOR_ROLES = new Set(["heading", "navigation", "main", "contentinfo", "banner", "region", "link", "button", "radio", "textbox", "math", "MathMLMath", "progressbar", "status"]);
const OUT = path.resolve(process.cwd(), "..", "docs", "a11y");

test.skip(({ browserName }) => browserName !== "chromium", "reads Chromium's own accessibility tree");

for (const route of ["/", "/fix/", "/how/"]) {
  test(`accessibility tree rotor order on ${route}`, async ({ page }) => {
    await page.goto(route);
    if (route === "/fix/") await expect(page.getByRole("button", { name: /3 test page/ })).toBeVisible(); // it is there once the page is ready
    const cdp = await page.context().newCDPSession(page);
    const { nodes } = (await cdp.send("Accessibility.getFullAXTree")) as { nodes: AXNode[] };
    const byId = new Map(nodes.map((n) => [n.nodeId, n]));
    const lines: string[] = [];
    const walk = (n: AXNode | undefined, depth: number) => {
      if (!n) return;
      const role = n.role?.value ?? "";
      if (!n.ignored && ROTOR_ROLES.has(role)) {
        const level = n.properties?.find((p) => p.name === "level")?.value.value;
        lines.push(`${role}${level ? ` ${level}` : ""}: ${(n.name?.value ?? "").replace(/\s+/g, " ").trim()}`);
      }
      for (const c of n.childIds ?? []) walk(byId.get(c), depth + 1);
    };
    walk(nodes[0], 0);
    fs.mkdirSync(OUT, { recursive: true });
    const file = path.join(OUT, `rotor-${route === "/" ? "home" : route.replaceAll("/", "")}.txt`);
    fs.writeFileSync(file, lines.join("\n") + "\n");

    expect(lines[0]).toMatch(/^link: Skip to main content/);
    expect(lines.filter((l) => l.startsWith("heading 1"))).toHaveLength(1);
    expect(lines.some((l) => l.startsWith("main"))).toBe(true);
    expect(lines.some((l) => l.startsWith("navigation"))).toBe(true);
    expect(lines.every((l) => !/^(button|link|radio|textbox): $/.test(l))).toBe(true); // every control has a name
    if (route === "/fix/") expect(lines.filter((l) => l.startsWith("button:")).length).toBeGreaterThanOrEqual(2);
    if (route === "/") expect(lines.filter((l) => /^(math|MathMLMath)/.test(l)).length).toBeGreaterThanOrEqual(5);
  });
}
