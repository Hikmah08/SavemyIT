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

test("password entry stays masked after viewport changes and exposes accessible visibility state", () => {
  assert.match(page, /type=\{showPassword \? "text" : "password"\}/);
  assert.match(page, /remaskPasswordOnViewportChange = \(\) => setShowPassword\(false\)/);
  assert.match(page, /addEventListener\("orientationchange", remaskPasswordOnViewportChange\)/);
  assert.match(page, /aria-label=\{showPassword \? "Hide password" : "Show password"\}/);
  assert.match(page, /aria-pressed=\{showPassword\}/);
  assert.match(page, /autoComplete="current-password"/);
  assert.match(page, /autoComplete="new-password"/);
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
  assert.match(page, /const needsUnverified = availabilityFilter === "all" \|\| availabilityFilter === "unverified"/);
  assert.match(page, /include_unverified: needsUnverified/);
  assert.match(page, /Review original listing/);
  assert.match(page, /Eligibility:/);
});

test("profile metrics and location are computed, never hardcoded", () => {
  assert.doesNotMatch(page, /"94%"|"40%"/);
  assert.match(page, /computeProfileCompleteness\(profile, skillRecords\)/);
  assert.doesNotMatch(page, /setLocationFilter\("Lagos"\)/);
  assert.match(page, /findNearestSupportedCity\(pos\.coords\.latitude, pos\.coords\.longitude\)/);
  assert.doesNotMatch(page, /completeness_percentage \?\? 90/);
});

test("approval sends the reviewed hash and submission is never presented as delivered by SavemyIT", () => {
  assert.match(page, /approveApplication\(app\.id, app\.content_hash\)/);
  assert.match(page, /recordExternalSubmission\(app\.id\)/);
  assert.doesNotMatch(page, /Submitted Successfully|Submission verified and completed|Cryptographically sealed/);
  assert.match(page, /SavemyIT never sends applications to employers/);
});

test("no false verification or encryption claims", () => {
  assert.doesNotMatch(page, /Email Verification Status: Verified/);
  assert.doesNotMatch(page, /Private & Encrypted/);
  assert.doesNotMatch(page, /Verified skills successfully merged/);
});

test("dialogs are accessible and undergraduate filter is a real switch", () => {
  const modal = readFileSync(new URL("./src/components/Modal.tsx", import.meta.url), "utf8");
  assert.match(modal, /role="dialog"/);
  assert.match(modal, /aria-modal="true"/);
  assert.match(modal, /event\.key === "Escape"/);
  assert.doesNotMatch(page, /fixed inset-0 z-50 flex items-center justify-center/);
  assert.match(page, /role="switch"\s+aria-checked=\{undergraduateOnly\}/);
});

// Importing .ts directly needs Node's built-in type stripping (Node >= 22.18 / 23.6).
test("geolocation resolves only nearby supported cities", { skip: !process.features?.typescript && "Node without TypeScript stripping" }, async () => {
  const { findNearestSupportedCity } = await import("./src/lib/geo.ts");
  assert.equal(findNearestSupportedCity(6.45, 3.4)?.city, "Lagos");
  assert.equal(findNearestSupportedCity(7.15, 3.35)?.city, "Abeokuta");
  assert.equal(findNearestSupportedCity(9.06, 7.49)?.city, "Abuja");
  assert.equal(findNearestSupportedCity(-33.9, 18.4), null); // Cape Town: unsupported, no guess
});

test("finder filters apply automatically, ignore stale responses and stay separate from preferences", () => {
  assert.match(page, /requestId !== searchRequestRef\.current/);
  assert.match(page, /setTimeout\(\(\) => void runOpportunitySearch\(false\), 400\)/);
  assert.doesNotMatch(page, /locationFilter/);
  // Preferences tab has its own location selection.
  const prefs = page.slice(page.indexOf("TAB: INTERNSHIP PREFERENCES"), page.indexOf("TAB: SETTINGS"));
  assert.match(prefs, /value=\{prefCountry\}/);
  assert.doesNotMatch(prefs, /selectedCountry|handleCountryChange/);
});

const tsSkip = { skip: !process.features?.typescript && "Node without TypeScript stripping" };

test("autofill fills empty fields only and never overwrites user entries without consent", tsSkip, async () => {
  const { mergeAutofill } = await import("./src/lib/applicationForm.ts");
  const defs = [
    { field_name: "full_name", field_label: "Name", prefilled_value: "Ada Obi", source_provenance: "Profile", is_required: true, is_missing: false },
    { field_name: "phone", field_label: "Phone", prefilled_value: "+234 801 000 0000", source_provenance: "Contact", is_required: true, is_missing: false },
    { field_name: "cgpa", field_label: "CGPA", prefilled_value: "", source_provenance: "Missing", is_required: false, is_missing: false },
    { field_name: "availability", field_label: "Availability", prefilled_value: "", source_provenance: "Missing", is_required: true, is_missing: true },
  ];
  const first = mergeAutofill({ phone: "+234 999 111 2222" }, defs);
  assert.equal(first.values.full_name, "Ada Obi");
  assert.equal(first.values.phone, "+234 999 111 2222"); // user's entry kept
  assert.deepEqual(first.filled, ["full_name"]);
  assert.deepEqual(first.conflicts, ["phone"]);
  assert.deepEqual(first.missingRequired, ["availability"]); // nothing invented
  assert.equal(first.values.cgpa, undefined);
  const replaced = mergeAutofill(first.values, defs, new Set(["phone"]));
  assert.equal(replaced.values.phone, "+234 801 000 0000"); // only after explicit choice
});

test("form validation mirrors the backend rules", tsSkip, async () => {
  const { validateFieldValue, normaliseFormValues } = await import("./src/lib/applicationForm.ts");
  assert.equal(validateFieldValue("email", "ada@example.com"), null);
  assert.match(validateFieldValue("email", "ada@"), /valid email/);
  assert.match(validateFieldValue("year", "27"), /four-digit/);
  assert.match(validateFieldValue("url", "linkedin.com/in/ada"), /http/);
  assert.equal(validateFieldValue("date", "2027-01-15"), null);
  assert.equal(validateFieldValue("tel", ""), null); // empty optional is fine
  assert.deepEqual(normaliseFormValues({ a: "  x ", b: "   " }), { a: "x" });
});

test("tags use the shared Badge component", () => {
  assert.doesNotMatch(page, /<span className=\{?[`"][^`"]*text-\[10px\][^`"]*rounded/);
  assert.match(page, /<Badge tone=\{AVAILABILITY_TONES\[status\]/);
});

test("found opportunities provide Application Studio access and an icon redirect arrow", () => {
  assert.match(page, /onClick=\{\(\) => void handleCreateApp\(opp\.id\)\}/);
  assert.match(page, />\s*<Briefcase[^>]*\/>\s*\{creatingAppId === opp\.id \? "Opening…" : "Application Studio"\}/);
  assert.match(page, /<ArrowUpRight\b/);
  assert.doesNotMatch(page, />Open official application form<\/a>/);
});
