import assert from "node:assert/strict";
import { mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { templateText } from "./src/words.mjs";

const root = fileURLToPath(new URL(".", import.meta.url));
const flags = process.argv.slice(2);
assert.ok(flags.every((flag) => flag === "--qa" || flag === "--check") && flags.length <= 1,
    "Pass either --qa or --check, or run without flags to build the public files.");
const qa = flags.includes("--qa");
const check = flags.includes("--check");
const read = (name) => readFile(join(root, name), "utf8");
const publicRoot = join(root, qa ? ".runs/qa" : "public");
const availableStory = await readdir(join(root, "art/garage/story/web")).catch(error => {
    if (error.code !== "ENOENT") throw error;
    return [];
});
const storyFiles = availableStory.filter(name =>
    /^(intro|relay|eclipse|epilogue)\.(webp|mp4)$|^intro\.(en|ru)\.vtt$/.test(name)).sort();
const assets = {
    "bikes/vector.glb":"art/garage/vector.glb",
    "bikes/manta.glb":"art/garage/manta.glb",
    "bikes/modules.glb":"art/garage/upgrade-modules.glb",
    "garage/iskra.webp":"art/garage/iskra-thumb.webp",
    "garage/vector.webp":"art/garage/vector-thumb.webp",
    "garage/manta.webp":"art/garage/manta-thumb.webp",
    "courses/relay.glb":"art/garage/relay-arch.glb",
    "courses/eclipse.glb":"art/garage/eclipse-rocks.glb",
    ...Object.fromEntries(storyFiles.map(file => ["story/" + file,"art/garage/story/web/" + file])),
};
const escapeHtml = (text) => text.replace(/[&<>"']/g, (char) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);

const [template, style, ...licenses] = await Promise.all([
    read("index.template.html"),
    read("src/style.css"),
    read("../../LICENSE"),
    read("licenses/Three.js-MIT.txt"),
    read("licenses/Meshoptimizer-MIT.txt"),
]);
const notices = licenses.map((license) => license.trim()).join("\n\n");
assert.ok(!notices.includes("-->"), "A license needs escaping before it can appear in an HTML comment.");
const bundled = await build({
    absWorkingDir: root,
    entryPoints: ["src/game.mjs"],
    write: false,
    bundle: true,
    minify: true,
    platform: "browser",
    format: "esm",
    legalComments: "inline",
    supported: { "inline-script": false },
    loader: { ".glb": "dataurl", ".wav": "dataurl", ".m4a": "dataurl", ".webp": "dataurl", ".png": "dataurl" },
    define: { __DOCK17_QA__: JSON.stringify(qa), __DOCK17_STORY_ASSETS__:JSON.stringify(storyFiles) },
});
// Resolve authored UI artwork into the stylesheet so both locale files stay standalone.
const uiStyle = await build({
    absWorkingDir: root,
    stdin: { contents: '@import "./garage.css"; @import "./campaign.css";\n' + style, loader: "css", resolveDir: join(root, "src"), sourcefile: "style.css" },
    write: false,
    bundle: true,
    minify: true,
    loader: { ".png": "dataurl", ".webp": "dataurl" },
    supported: { "inline-style": false },
});
for (const lang of ["en", "ru"]) {
    const page = template.replace(/\{\{(\w+)\}\}/g, (_, key) => {
        assert.ok(Object.hasOwn(templateText[lang], key), "Missing " + lang + " copy for " + key);
        return escapeHtml(templateText[lang][key]);
    }).replace("<!--INLINE_CSS-->", () => uiStyle.outputFiles[0].text)
        .replace("<!--INLINE_JS-->", () => bundled.outputFiles[0].text)
        .replace("<!--LICENSE_NOTICES-->", () => "<!--\n" + notices + "\n-->");
    const bytes = Buffer.byteLength(page);
    assert.ok(bytes <= 4_400_000, "The standalone build exceeds the 4,400,000-byte budget: " + bytes);
    const destination = join(publicRoot, lang === "ru" ? "ru/index.html" : "index.html");
    if (check) {
        assert.equal(await readFile(destination, "utf8"), page, "Regenerate the committed " + lang + " build.");
    } else {
        await mkdir(dirname(destination), { recursive: true });
        await writeFile(destination, page);
    }
    console.log(lang + " · " + bytes + " bytes");
}

for (const [target, source] of Object.entries(assets)) {
    const destination = join(publicRoot, "assets", target);
    const bytes = await readFile(join(root, source));
    if (check) {
        assert.ok((await readFile(destination)).equals(bytes), "Regenerate " + target);
    } else {
        await mkdir(dirname(destination), {recursive:true});
        await writeFile(destination, bytes);
    }
}
