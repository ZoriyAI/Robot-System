"""Package the approved offline demonstration for GitHub Pages."""

import argparse
import html
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_URL = "https://zoriyai.github.io/Robot-System/"
REPOSITORY = "https://github.com/ZoriyAI/Robot-System"
sys.path.insert(0, str(ROOT))
from training.benchmark_table import release_history
MEDIA = {
    "hero-studio-preview": ("src", "studio-showcase.webp"),
    "hero-model-preview": ("src", "model-server-import.png"),
    "studio-workspace-preview": ("src", "studio-workspace.png"),
    "model-server-dashboard": ("src", "model-server-import.png"),
    "model-agent-comparison": ("src", "model-agent-comparison.png"),
    "mcp-demo": ("poster", "mcp-workflow-still.png"),
    "mcp-demo-source": ("src", "mcp-workflow.mp4"),
}



def documentation_link(match):
    file = match[1]
    if not (ROOT / "docs" / file).is_file():
        raise ValueError(f"Expected documentation file: {file}")
    return f'href="{REPOSITORY}/blob/main/docs/{file}"'


def performance_section():
    history = release_history()
    maximum = max((row["tokens_s"] or 0 for row in history["releases"]), default=0) or 1
    rows = []
    for row in history["releases"]:
        tag = html.escape(row["tag"])
        label = f'<a href="{REPOSITORY}/releases/tag/{tag}">{tag}</a>'
        note = html.escape(row["note"])
        if row["samples"]:
            value = row["tokens_s"]
            low, high = row["tokens_s_range"]
            values = (f'<meter min="0" max="{maximum:.6f}" value="{value:.6f}" '
                      f'aria-label="{tag}: {value:.1f} input tokens per second"></meter>'
                      f'<strong>{value:.1f}</strong> input tok/s'
                      f'<small>Range {low:.1f}–{high:.1f}; n={row["samples"]}; '
                      f'RSS median {row["rss_gib"]:.2f} GiB; held-out {html.escape(row["quality"])}</small>')
        else:
            values = "<strong>Not measured for this release</strong>"
        rows.append(f'<article class="release-observation"><div>{label}</div>'
                    f'<div>{values}<small>{note}</small></div></article>')
    scope = html.escape(history["scope"])
    return (
        '<section id="release-performance" class="block wrap">'
        '<style>#release-performance .release-observation{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);'
        'gap:.7rem;padding:1rem 0;border-bottom:1px solid currentColor}'
        '#release-performance small,#release-performance meter{display:block}'
        '#release-performance meter{width:100%;height:1rem;margin:0 0 .4rem}'
        '@media(max-width:540px){#release-performance .release-observation{grid-template-columns:1fr}}</style>'
        '<h2>Performance by release</h2>'
        f'<p>{scope}. Qwen2.5-0.5B, 20 GiB, 4 vCPUs, 32 steps, FP32 CPU LoRA. '
        'Bars show median input throughput of new observations, not an overall OS speed score.</p>'
        '<p>Historical sample sizes are small and test conditions differ. No speedup is proven by these observations. '
        'A missing measurement is not zero and is not carried forward from an earlier release.</p>'
        + "".join(rows) +
        '<h3>Studio responsiveness · beta.4</h3>'
        '<p>One RAM edit: seven prerequisite requests reduced to one in the same Chromium scenario. '
        'This is a request-count result, not a CPU speed measurement. '
        f'<a href="{REPOSITORY}/blob/main/docs/STUDIO.en.md#first-run-improvements">Reproduction</a>.</p>'
        f'<p><a href="{REPOSITORY}/blob/main/docs/RELEASE-PERFORMANCE.json">Release-to-receipt index</a> · '
        f'<a href="{REPOSITORY}/blob/main/docs/CPU-TRAINING-RESULTS.json">Raw benchmark evidence</a> · '
        f'<a href="{REPOSITORY}/blob/main/docs/BENCHMARKS.en.md">Methodology</a></p></section>'
    )


def build_language(destination, language):
    russian = language == "ru"
    directory = destination / "ru" if russian else destination
    directory.mkdir(parents=True, exist_ok=True)
    filename = "complete.ru.html" if russian else "complete.html"
    url = PUBLIC_URL + ("ru/" if russian else "")
    source = (ROOT / "presentation" / filename).read_text(encoding="utf-8")
    source = re.sub(r'href="\.\./docs/([A-Za-z0-9_.-]+\.(?:md|json))"', documentation_link, source)
    source = source.replace('href="../README.md"', f'href="{REPOSITORY}/"')
    source = source.replace('href="../CHANGELOG.md"', f'href="{REPOSITORY}/blob/main/CHANGELOG.md"')
    source = source.replace('href="../LICENSE"', f'href="{REPOSITORY}/blob/main/LICENSE"')
    relative = "../" if russian else ""
    source = source.replace('href="../docs/model-server-preview.html',
                            f'href="{relative}model-server/')
    if russian:
        source = source.replace('href="complete.html"', 'href="../"')
    else:
        source = source.replace('href="complete.ru.html"', 'href="ru/"')
    metadata = {
        "og:type": "website",
        "og:title": "Robot-System",
        "og:description": ("Подключите модель к OpenCode, дообучите её на CPU или проверьте команды робота в виртуальной машине."
                           if russian else
                           "Connect a model to OpenCode, fine-tune on CPUs, or test robot commands in a virtual machine."),
        "og:locale": "ru_RU" if russian else "en_US",
        "og:locale:alternate": "en_US" if russian else "ru_RU",
        "og:url": url,
        "og:image": PUBLIC_URL + "robot-system.png",
        "og:image:alt": ("Robot-System с эмблемой проекта" if russian else "Robot-System with the project mark"),
        "og:image:width": "1280",
        "og:image:height": "640",
    }
    tags = [f'  <meta property="{key}" content="{html.escape(value, quote=True)}">'
            for key, value in metadata.items()]
    tags.extend([f'  <link rel="canonical" href="{url}">',
                 f'  <link rel="alternate" hreflang="en" href="{PUBLIC_URL}">',
                 f'  <link rel="alternate" hreflang="ru" href="{PUBLIC_URL}ru/">',
                 f'  <link rel="alternate" hreflang="x-default" href="{PUBLIC_URL}">',
                 '  <meta name="twitter:card" content="summary_large_image">'])
    source = source.replace("</head>", "\n".join(tags) + "\n</head>", 1)
    icon = relative + "favicon.ico"
    source = re.sub(r'href="data:image/x-icon;base64,[^"]+"', f'href="{icon}"', source, count=1)
    phone = f"model-server-import-phone.{language}.png"
    skills = f"studio-skills.{language}.webp"
    recovery = f"training-resume-phone.{language}.png"
    source = source.replace(f'href="../docs/assets/{skills}"', f'href="{relative}{skills}"')
    source = source.replace(f'href="../docs/assets/{recovery}"', f'href="{relative}{recovery}"')
    media = {**MEDIA, "hero-model-phone": ("srcset", phone), "model-server-phone": ("srcset", phone),
             "skills-run-preview": ("src", skills), "training-resume-preview": ("src", recovery)}
    for element, (attribute, filename) in media.items():
        pattern = rf'(<[^>]+\bid="{element}"[^>]*?\s{attribute}=")data:[^"]+'
        source, found = re.subn(pattern, lambda match: match[1] + relative + filename, source, count=1)
        if found != 1:
            raise ValueError(f"Missing embedded media: {element}")
    if not russian:
        source = source.replace("</main>", performance_section() + "</main>", 1)
    (directory / "index.html").write_text(source, encoding="utf-8")


def build(destination):
    for language in ("en", "ru"):
        build_language(destination, language)
    shutil.copyfile(ROOT / "docs/assets/robot-system.png", destination / "robot-system.png")
    shutil.copyfile(ROOT / "docs/assets/studio-update.png", destination / "studio-update.png")
    prototype = destination / "model-server"
    prototype.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "docs/model-server-preview.html", prototype / "index.html")
    image_files = {filename for _, filename in MEDIA.values()}
    image_files.update(f"model-server-import-phone.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-skills.{language}.webp" for language in ("en", "ru"))
    image_files.update(f"training-resume-phone.{language}.png" for language in ("en", "ru"))
    for filename in sorted(image_files):
        shutil.copyfile(ROOT / "docs/assets" / filename, destination / filename)
    shutil.copyfile(ROOT / "presentation" / "favicon.ico", destination / "favicon.ico")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.destination)


if __name__ == "__main__":
    main()
