import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const page = readFileSync(new URL("./src/app/page.tsx", import.meta.url), "utf8");
const styles = readFileSync(new URL("./src/app/globals.css", import.meta.url), "utf8");

test("theme uses shared semantic tokens for both color modes", () => {
  for (const token of ["--canvas", "--surface", "--text", "--text-muted", "--border", "--accent", "--danger", "--warning", "--success"]) {
    assert.match(styles, new RegExp(`${token}:`));
  }
  assert.match(styles, /\.dark\s*\{[\s\S]*?--canvas:/);
  assert.match(styles, /@theme inline/);
  assert.doesNotMatch(page, /#[0-9a-fA-F]{3,8}(?![0-9a-fA-F;])/);
  assert.doesNotMatch(page, /(?:bg|text|border)-(?:gray|emerald|green|red|amber|yellow|blue|purple)-\d+/);
});

test("app shell has accessible mobile navigation and responsive content", () => {
  assert.match(page, /aria-label="Open navigation menu"/);
  assert.match(page, /aria-expanded=\{mobileNavOpen\}/);
  assert.match(page, /fixed inset-y-0 left-0[\s\S]*?lg:relative/);
  assert.match(page, /p-3 sm:p-5 lg:p-8/);
  assert.match(styles, /@media \(max-width: 767px\)/);
  assert.match(styles, /grid-cols-3,[\s\S]*?grid-cols-2/);
});

test("opportunities expose source provenance, status and honest feed states", () => {
  for (const value of ["open", "evergreen_program", "evergreen_portal", "closed", "unverified"]) {
    assert.match(page, new RegExp(`\\b${value}\\b`));
  }
  assert.match(page, /original_post_url\s*\|\|\s*opp\.url/);
  assert.match(page, /role="status"/);
  assert.match(page, /role="alert"/);
  assert.match(page, /does not substitute demo records/);
  assert.match(page, /useState\("verified"\)/);
  assert.match(page, /include_unverified: availabilityFilter === "all" \|\| availabilityFilter === "unverified"/);
  assert.match(page, /Review original listing/);
  assert.match(page, /Eligibility:/);
});
