import { describe, expect, it } from "vitest";
import { render } from "../../scripts/tokens.mjs";
import tokens from "./tokens.json";
import tokensCss from "./tokens.css?raw";
import componentsCss from "./components.css?raw";

const read = (p: string) => (p.includes("tokens") ? tokensCss : componentsCss);
const defined = (css: string) => new Set([...css.matchAll(/(--[a-z0-9-]+)\s*:/g)].map((m) => m[1]));
const used = (css: string) => new Set([...css.matchAll(/var\((--[a-z0-9-]+)/g)].map((m) => m[1]));

describe("design tokens", () => {
  it("tokens.css is what tokens.mjs generates from tokens.json", () => {
    expect(read("./tokens.css")).toBe(render(tokens));
  });

  it("every var(--x) in components.css is defined in tokens.css", () => {
    const have = defined(read("./tokens.css"));
    const missing = [...used(read("./components.css"))].filter((v) => !have.has(v));
    expect(missing).toEqual([]);
  });

  it("uses the Workbench values and resolves the link alias", () => {
    const css = read("./tokens.css");
    expect(css).toContain("--ground: #121212;");
    expect(css).toContain("--signal-text: #ffd400;");
    expect(css).toContain("--link: var(--signal-text);");
    expect(css).not.toMatch(/\{[a-z-]+\}/);
    expect(css).toContain("--size-touch: 44px;");
    expect(css).toContain("--font-mono:");
  });

  it("components.css carries the two adjustments", () => {
    const css = read("./components.css");
    expect(css).toMatch(/\.st-chips \{[^}]*overflow-x: auto/);
    expect(css).toMatch(/\.st-answer \.st-btn \{[^}]*min-height: var\(--size-touch\)/);
  });

  it("user text breaks a long unbroken token instead of widening the page", () => {
    expect(read("./components.css")).toMatch(/\.st-user-text \{[^}]*overflow-wrap: anywhere/);
  });
});
