/**
 * Google Fonts sometimes returns extensionless `/l/font?kit=` URLs.
 * Next 15.5 reads the file extension with a non-null assertion and
 * `next build` crashes: Cannot read properties of null (reading '1').
 * The 15.x backport is still open (vercel/next.js#101175); 16.4.3+ has the fix.
 * Derive the extension from the URL path, and use woff2 when the path has none
 * (the user agent Next sends asks Google for WOFF2).
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const LOADER_REL = "node_modules/next/dist/compiled/@next/font/dist/google/loader.js";

function loaderPath(): string | null {
  const candidates = [
    path.join(process.cwd(), LOADER_REL),
    path.join(path.dirname(fileURLToPath(import.meta.url)), "..", LOADER_REL),
  ];
  return candidates.find((candidate) => fs.existsSync(candidate)) ?? null;
}

const UNSAFE =
  "const ext = /\\.(woff|woff2|eot|ttf|otf)$/.exec(googleFontFileUrl)[1];";

const SAFE = [
  "const pathname = googleFontFileUrl.split(/[?#]/, 1)[0];",
  "const ext = /\\.(woff|woff2|eot|ttf|otf)$/.exec(pathname)?.[1] ?? 'woff2';",
].join("\n            ");

export function patchNextFontLoader(): void {
  const loader = loaderPath();
  if (!loader) return;
  const source = fs.readFileSync(loader, "utf8");
  if (source.includes(SAFE)) return;
  if (!source.includes(UNSAFE)) {
    throw new Error(
      "next/font Google loader no longer matches the extensionless-URL patch. " +
        "Update frontend/scripts/patch-next-font-loader.ts before building.",
    );
  }
  fs.writeFileSync(loader, source.replace(UNSAFE, SAFE));
}
