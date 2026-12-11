"""Package the approved offline demonstration for GitHub Pages."""

import argparse
import html
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_URL = "https://zoriyai.github.io/Robot-System/"
REPOSITORY = "https://github.com/ZoriyAI/Robot-System"


def build(destination):
    destination.mkdir(parents=True, exist_ok=True)
    source = (ROOT / "presentation/complete.html").read_text(encoding="utf-8")
    for local, github in {
        "../docs/CPU-TRAINING.md": "blob/main/docs/CPU-TRAINING.md",
        "../docs/BENCHMARKS.md": "blob/main/docs/BENCHMARKS.md",
        "../docs/STUDIO.md": "blob/main/docs/STUDIO.md",
        "../docs/ISO.md": "blob/main/docs/ISO.md",
        "../README.md": "",
        "../LICENSE": "blob/main/LICENSE",
    }.items():
        if f'href="{local}"' not in source:
            raise ValueError(f"Expected presentation link: {local}")
        source = source.replace(f'href="{local}"', f'href="{REPOSITORY}/{github}"')
    metadata = {
        "og:type": "website",
        "og:title": "Robot-System · Viewfinder",
        "og:description": "An x86-64 robot OS and a CPU-only language-model training lab.",
        "og:url": PUBLIC_URL,
        "og:image": PUBLIC_URL + "robot-system.png",
        "og:image:alt": "Robot-System Viewfinder interface with an optical mark",
        "og:image:width": "1280",
        "og:image:height": "640",
    }
    tags = [f'  <meta property="{key}" content="{html.escape(value, quote=True)}">'
            for key, value in metadata.items()]
    tags.extend([f'  <link rel="canonical" href="{PUBLIC_URL}">',
                 '  <meta name="twitter:card" content="summary_large_image">'])
    source = source.replace("</head>", "\n".join(tags) + "\n</head>", 1)
    (destination / "index.html").write_text(source, encoding="utf-8")
    shutil.copyfile(ROOT / "docs/assets/robot-system.png", destination / "robot-system.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.destination)


if __name__ == "__main__":
    main()
