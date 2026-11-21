// Lists the licence of every installed package, direct and transitive, and fails on any that is
// not on the allow-list or the reviewed-exceptions list. No dependencies: it reads package.json
// files in node_modules and the dev flag from package-lock.json.
//
// Run: npm run licences   (also part of scripts/check.ps1)
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

// Permissive licences that need no review.
const ALLOWED = new Set([
  "MIT",
  "ISC",
  "BSD-2-Clause",
  "BSD-3-Clause",
  "Apache-2.0",
  "0BSD",
  "BlueOak-1.0.0",
  "CC0-1.0",
  "Unlicense",
  "Python-2.0",
]);

// Licences that were read and accepted by name. Anything else fails the check.
const REVIEWED = {
  "axe-core":
    "MPL-2.0 is file-level copyleft. axe-core is a dev dependency used only by the " +
    "accessibility tests. It is never bundled into the app, so nothing is redistributed.",
  "@fontsource/dm-sans":
    "OFL-1.1 (SIL Open Font License) permits bundling the font with an " +
    "application. The font files ship in the build; the package keeps its licence file.",
  "caniuse-lite":
    "CC-BY-4.0 browser-support data, read by build tooling only. It is a dev " +
    "dependency and is not shipped.",
  lightningcss:
    "MPL-2.0 is file-level copyleft. It is the CSS tool inside the Vite build " +
    "(a dev dependency). Its output is our own CSS; no lightningcss file is shipped or changed.",
  "lightningcss-win32-x64-msvc": "The Windows binary of lightningcss. Same reasoning as above.",
};

function licenceOf(manifest) {
  const { license, licenses } = manifest;
  if (typeof license === "string") return license;
  if (license && typeof license.type === "string") return license.type;
  if (Array.isArray(licenses))
    return licenses.map((entry) => entry.type ?? String(entry)).join(" OR ");
  return "UNKNOWN";
}

function isAllowed(expression) {
  // "(MIT OR Apache-2.0)" is fine when every alternative is allowed; AND needs every part allowed.
  const parts = expression.replace(/[()]/g, "").split(/\s+(?:OR|AND)\s+/);
  return parts.every((part) => ALLOWED.has(part.trim()));
}

const lock = JSON.parse(readFileSync(join(root, "package-lock.json"), "utf8"));
const rows = [];
for (const [path, entry] of Object.entries(lock.packages)) {
  if (path === "") continue;
  const manifestPath = join(root, path, "package.json");
  if (!existsSync(manifestPath)) continue; // an optional package for another platform
  const manifest = JSON.parse(readFileSync(manifestPath, "utf8"));
  rows.push({
    name: manifest.name ?? path,
    version: manifest.version,
    licence: licenceOf(manifest),
    dev: entry.dev === true,
  });
}

if (rows.length === 0) {
  // A report of nothing would pass, and mean nothing: the packages are not installed.
  console.error("No installed packages were found. Run npm ci in frontend/, then run this again.");
  process.exit(1);
}

const counts = new Map();
for (const row of rows) {
  const key = `${row.licence} (${row.dev ? "dev" : "shipped"})`;
  counts.set(key, (counts.get(key) ?? 0) + 1);
}
console.log(`Checked ${rows.length} installed packages.`);
for (const [key, count] of [...counts].sort())
  console.log(`  ${String(count).padStart(4)}  ${key}`);

const problems = rows.filter((row) => !isAllowed(row.licence) && !(row.name in REVIEWED));
for (const row of rows) {
  if (row.name in REVIEWED)
    console.log(`Reviewed: ${row.name}@${row.version} ${row.licence}. ${REVIEWED[row.name]}`);
}
if (problems.length > 0) {
  console.error("\nLicences that are not on the allow-list and have not been reviewed:");
  for (const row of problems) console.error(`  ${row.name}@${row.version}: ${row.licence}`);
  process.exit(1);
}
console.log("All licences are allowed or reviewed.");
