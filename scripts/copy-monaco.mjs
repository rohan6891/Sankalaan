// copy-monaco.mjs — Serve the Monaco editor from this app instead of a CDN.
// Copies monaco-editor's AMD build (a direct dependency) to public/monaco/vs
// (git-ignored); runs automatically before `npm run dev` and `npm run build`.
import { cpSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const source = join(root, "node_modules", "monaco-editor", "min", "vs");
const target = join(root, "public", "monaco", "vs");

rmSync(target, { recursive: true, force: true });
cpSync(source, target, { recursive: true });
console.log(`monaco-editor → ${target}`);
