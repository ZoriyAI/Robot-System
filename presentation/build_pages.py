"""Package the approved offline demonstration for GitHub Pages."""

import argparse
import html
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_URL = "https://zoriyai.github.io/Robot-System/"
REPOSITORY = "https://github.com/ZoriyAI/Robot-System"
MEDIA = {
    "hero-studio-preview": ("src", "studio-showcase.webp"),
    "studio-workspace-preview": ("src", "studio-workspace.png"),
    "mcp-demo": ("poster", "mcp-workflow-still.png"),
    "mcp-demo-source": ("src", "mcp-workflow.mp4"),
}



def documentation_link(match):
    file = match[1]
    if not (ROOT / "docs" / file).is_file():
        raise ValueError(f"Expected documentation file: {file}")
    return f'href="{REPOSITORY}/blob/main/docs/{file}"'


def build_language(destination, language):
    russian = language == "ru"
    directory = destination / "ru" if russian else destination
    directory.mkdir(parents=True, exist_ok=True)
    filename = "complete.ru.html" if russian else "complete.html"
    url = PUBLIC_URL + ("ru/" if russian else "")
    source = (ROOT / "presentation" / filename).read_text(encoding="utf-8")
    source = re.sub(r'href="\.\./docs/([A-Za-z0-9_.-]+\.(?:md|json))"', documentation_link, source)
    source = source.replace('href="../README.md"', f'href="{REPOSITORY}/"')
    source = source.replace('href="../LICENSE"', f'href="{REPOSITORY}/blob/main/LICENSE"')
    if russian:
        source = source.replace('href="complete.html"', 'href="../"')
    else:
        source = source.replace('href="complete.ru.html"', 'href="ru/"')
    metadata = {
        "og:type": "website",
        "og:title": "Robot-System · Видоискатель" if russian else "Robot-System · Viewfinder",
        "og:description": ("Viewfinder Studio, установочный ISO Robot X, симулятор с MCP и дообучение моделей на CPU."
                           if russian else
                           "Viewfinder Studio, the Robot X bootable ISO, an MCP simulator, and CPU fine-tuning."),
        "og:locale": "ru_RU" if russian else "en_US",
        "og:locale:alternate": "en_US" if russian else "ru_RU",
        "og:url": url,
        "og:image": PUBLIC_URL + "robot-system.png",
        "og:image:alt": ("Интерфейс Robot-System «Видоискатель» с оптическим знаком" if russian else
                         "Robot-System Viewfinder with its optical mark"),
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
    icon = "../favicon.ico" if russian else "favicon.ico"
    source = re.sub(r'href="data:image/x-icon;base64,[^"]+"', f'href="{icon}"', source, count=1)
    relative = "../" if russian else ""
    for element, (attribute, filename) in MEDIA.items():
        pattern = rf'(<[^>]+\bid="{element}"[^>]*?\s{attribute}=")data:[^"]+'
        source, found = re.subn(pattern, lambda match: match[1] + relative + filename, source, count=1)
        if found != 1:
            raise ValueError(f"Missing embedded media: {element}")
    (directory / "index.html").write_text(source, encoding="utf-8")


def build(destination):
    for language in ("en", "ru"):
        build_language(destination, language)
    shutil.copyfile(ROOT / "docs/assets/robot-system.png", destination / "robot-system.png")
    shutil.copyfile(ROOT / "docs/assets/studio-update.png", destination / "studio-update.png")
    for _, filename in MEDIA.values():
        shutil.copyfile(ROOT / "docs/assets" / filename, destination / filename)
    shutil.copyfile(ROOT / "presentation" / "favicon.ico", destination / "favicon.ico")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.destination)


if __name__ == "__main__":
    main()
