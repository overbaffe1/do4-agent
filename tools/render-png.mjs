#!/usr/bin/env node
// Отрисовать SVG витрины в PNG: превью для просмотра и карточку social-preview.png.
//
//   npm i --no-save @resvg/resvg-js
//   node tools/render-png.mjs
//
// Скрипт не обязателен для работы набора: на GitHub SVG показываются как есть.
// Для предпросмотра локально он подставляет значения CSS-переменных, потому что
// resvg (в отличие от браузера) var(--x) не раскрывает.

import { readFileSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);

let Resvg;
try {
  ({ Resvg } = require("@resvg/resvg-js"));
} catch {
  console.error("Нужен пакет @resvg/resvg-js: npm i --no-save @resvg/resvg-js");
  process.exit(1);
}

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const assets = join(root, ".github", "assets");

const LIGHT = {
  bg: "#F6EFE2", "bg-2": "#EDE2CE", "bg-card": "#EFE5D4", ink: "#221418",
  "ink-soft": "#5A454B", muted: "#7C656A", brass: "#8F5B14", "brass-hi": "#B8791F",
  violet: "#6D28D9", "violet-hi": "#7C3AED", crimson: "#9F1D35", teal: "#0F6E66",
  line: "rgba(34,20,24,0.14)", "line-strong": "rgba(143,91,20,0.36)",
  grid: "rgba(34,20,24,0.05)", "crys-a": "#E3B663", "crys-b": "#C2882E",
  "crys-c": "rgba(124,58,237,0.86)", "crys-d": "rgba(91,33,182,0.94)", node: "#FFFBEB",
};

const socialOnly = process.argv.includes("--social-only");

const targets = socialOnly
  ? [["social-preview.svg", "social-preview.png", 1280]]
  : [
      ["banner-still.svg", "banner.png", 1280],
      ["banner-compact-still.svg", "banner-compact.png", 760],
      ["pipeline.svg", "pipeline.png", 1280],
      ["social-preview.svg", "social-preview.png", 1280],
      ["signature.svg", "signature.png", 960],
    ];

function inlineVariables(svg, palette, background) {
  const expanded = svg.replace(/var\(--([a-z0-9-]+)\)/g, (m, key) => palette[key] ?? m);
  return expanded.replace(/@media \(prefers-color-scheme: dark\) \{[\s\S]*?\n  \}\n/g, "");
}

for (const [source, out, width] of targets) {
  const svg = readFileSync(join(assets, source), "utf8");
  const png = new Resvg(inlineVariables(svg, LIGHT), {
    fitTo: { mode: "width", value: width },
    background: LIGHT.bg,
    font: { loadSystemFonts: true },
  }).render().asPng();
  writeFileSync(join(assets, out), png);
  console.log(`  ✓ .github/assets/${out}`);
}
