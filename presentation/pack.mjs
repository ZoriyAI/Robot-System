import { readFile, writeFile } from "node:fs/promises";

const read = (file) => readFile(new URL(file, import.meta.url), "utf8");
const [template, css, script] = await Promise.all(["index.html", "style.css", "motion-app.js"].map(read));
const notices = await Promise.all(["../LICENSE", "../licenses/Motion-MIT.md",
  "../licenses/Framer-Motion-MIT.md"].map(read));
const icon = (await readFile(new URL("favicon.ico", import.meta.url))).toString("base64");
const assets = await Promise.all([
  ["src", "studio-workspace.png", "image/png"],
  ["src", "studio-showcase.webp", "image/webp"],
  ["poster", "mcp-workflow-still.png", "image/png"],
  ["src", "mcp-workflow.mp4", "video/mp4"],
].map(async ([attribute, filename, type]) => {
  const asset = await readFile(new URL(`../docs/assets/${filename}`, import.meta.url));
  return [`${attribute}="../docs/assets/${filename}"`, `${attribute}="data:${type};base64,${asset.toString("base64")}"`];
}));
const english = JSON.parse(await read("english.json"));

function englishPage(page) {
  // Translate static text and attribute values before inlining scripts and styles.
  return page.replace(/(?<=>)[^<>]+(?=<)|(?<==")[^"]+(?=")/gu, segment => {
    const phrase = segment.trim();
    if (!/\p{Script=Cyrillic}/u.test(phrase)) return segment;
    if (!Object.hasOwn(english, phrase)) throw new Error(`Missing English translation: ${phrase}`);
    const translated = english[phrase].replaceAll("&", "&amp;").replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
    return segment.replace(phrase, () => translated);
  })
    .replace('<html lang="ru">', '<html lang="en">')
    .replace('href="../docs/README.ru.md" hreflang="ru"', 'href="../docs/README.ru.md" lang="ru" hreflang="ru"')
    .replace('href="complete.html" lang="en" hreflang="en" data-language-switch aria-label="English site">EN',
             'href="complete.ru.html" lang="ru" hreflang="ru" data-language-switch aria-label="Русская версия">RU')
    .replace(/href="\.\.\/docs\/(CPU-TRAINING|BENCHMARKS|STUDIO|QUICKSTART|DEMONSTRATIONS|ISO|ROBOT-AGENTS|PUBLIC-ROADMAP)\.md"/g,
             'href="../docs/$1.en.md"');
}

for (const [filename, page] of [["complete.html", englishPage(template)], ["complete.ru.html", template]]) {
  const withMedia = assets.reduce((html, [asset, media]) => html.replace(asset, media), page);
  const standalone = withMedia
    .replace('<link rel="stylesheet" href="style.css">', () => `<style>\n${css}</style>`)
    .replace('href="favicon.ico"', `href="data:image/x-icon;base64,${icon}"`)
    .replace('  <script defer src="motion-app.js"></script>\n', "")
    .replace("</body>", () => `<script>\n${script}</script>\n</body>\n<!--\n${notices.join("\n\n")}\n-->`);
  if (standalone === page || /<script[^>]+src=/.test(standalone) || /(?:src|poster)="..\/docs\/assets\//.test(standalone)) {
    throw new Error("Presentation assets were not embedded");
  }
  await writeFile(new URL(filename, import.meta.url), standalone);
}
