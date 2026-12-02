// Generates illustrated avatars into /public/avatars with DiceBear (CC0 style: notionists).
// Usage: node scripts/generate-avatars.mjs   (needs: npm i -D @dicebear/core @dicebear/collection)
// To use real photos instead, drop files into /public/avatars and update lib/data.ts.
import { createAvatar } from "@dicebear/core";
import * as styles from "@dicebear/collection";
import { mkdirSync, writeFileSync } from "node:fs";

const STYLE = "notionists";
// Kanbo pastels: peach, mint, sky, lilac, butter
const BACKGROUNDS = ["ffd6c2", "cdefd9", "cfe3ff", "e2d9ff", "fff1b8"];
const PEOPLE = [
  "Priya Nair",
  "Mia Okafor",
  "Leo Martins",
  "Jonas Weber",
  "Hana Sato",
  "Sam Rivera",
  "Elif Demir",
  "Noah Fischer",
];

mkdirSync("public/avatars", { recursive: true });
PEOPLE.forEach((name, i) => {
  const slug = name.toLowerCase().replace(/[^a-z]+/g, "-");
  const svg = createAvatar(styles[STYLE], {
    seed: name,
    backgroundColor: [BACKGROUNDS[i % BACKGROUNDS.length]],
  }).toString();
  writeFileSync(`public/avatars/${slug}.svg`, svg);
});
console.log(`✓ ${PEOPLE.length} avatars (${STYLE})`);
