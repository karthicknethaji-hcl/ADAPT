// Checks what the production build produced (spec 01 FND-16, non-negotiable 7): the built HTML and
// CSS name no network address, and the fonts are bundled with the app. The JavaScript bundle is
// not scanned: libraries keep documentation links in strings that are never fetched.
//
// Run after `vite build`: npm run build does it for you.
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const dist = join(dirname(fileURLToPath(import.meta.url)), "..", "dist");
const ADDRESS =
  /(?:https?:)?\/\/[a-z0-9.-]+\.[a-z]{2,}[^"') ]*|https?:\/\/(?:localhost|\d{1,3}(?:\.\d{1,3}){3}|\[[0-9a-f:]+\])[^"') ]*/gi;

const assets = readdirSync(join(dist, "assets"));
const checked = [
  "index.html",
  ...assets.filter((name) => name.endsWith(".css")).map((name) => `assets/${name}`),
];
const found = [];
for (const file of checked) {
  const text = readFileSync(join(dist, file), "utf8");
  for (const match of text.matchAll(ADDRESS)) found.push(`${file}: ${match[0]}`);
}
const fonts = assets.filter((name) => name.endsWith(".woff2"));

if (found.length > 0) {
  console.error("The build names a network address:");
  for (const line of found) console.error(`  ${line}`);
  process.exit(1);
}
if (fonts.length === 0) {
  console.error("The build holds no font files, so the fonts would not be bundled.");
  process.exit(1);
}
console.log(
  `Build check passed (${checked.length} files scanned, ${fonts.length} font files bundled).`,
);
