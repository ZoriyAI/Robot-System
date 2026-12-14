"""Package the approved offline demonstration for GitHub Pages."""

import argparse
import html
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_URL = "https://zoriyai.github.io/Robot-System/"
REPOSITORY = "https://github.com/ZoriyAI/Robot-System"
sys.path.insert(0, str(ROOT))
from training.benchmark_table import release_history
GIF_IDS = {record["id"] for record in json.loads(
    (ROOT / "presentation" / "demonstrations.json").read_text(encoding="utf-8"))}
MEDIA = {
    "hero-studio-preview": ("src", "studio-showcase.webp"),
    "hero-model-preview": ("src", "model-server-import.png"),
    "studio-workspace-preview": ("src", "studio-workspace.png"),
    "model-server-dashboard": ("src", "model-server-import.png"),
    "mcp-demo": ("poster", "mcp-workflow-still.png"),
    "mcp-demo-source": ("src", "mcp-workflow.mp4"),
    "studio-first-demo": ("poster", "studio-first-launch.webp"),
    "studio-first-demo-source": ("src", "studio-first-launch.mp4"),
    "robot-x-recovery-replay": ("poster", "robot-x-console-recovery.png"),
    "robot-x-recovery-replay-source": ("src", "robot-x-console-recovery.mp4"),
}



def documentation_link(match):
    file, suffix = match.groups()
    if not (ROOT / "docs" / file).is_file():
        raise ValueError(f"Expected documentation file: {file}")
    return f'href="{REPOSITORY}/blob/main/docs/{file}{suffix or ""}"'


def performance_section(russian=False):
    history = release_history()
    maximum = max((row["tokens_s"] or 0 for row in history["releases"]), default=0) or 1
    language = {
        "title": "Скорость по версиям", "tokens": "входных ток./с", "range": "Диапазон",
        "rss": "Медиана RSS", "gib": "ГиБ", "heldout": "на отложенных примерах",
        "missing": "В этой версии замера нет",
        "intro": "Qwen2.5-0.5B, 20 ГиБ, 4 vCPU, 32 шага и LoRA на CPU в FP32. Длина полосы показывает медианную скорость чтения входных токенов.",
        "scope": "Исторические выборки малы. Условия различаются, поэтому по этим наблюдениям нельзя подтвердить ускорение. Версии без нового замера оставлены пустыми.",
        "studio": "Отклик Studio · beta.4", "request": "Одна правка RAM отправляла семь запросов. После исправления тот же тест Chromium фиксирует один запрос.",
        "how": "Как повторить", "index": "Замеры по версиям", "raw": "Исходные прогоны", "method": "Методика",
    } if russian else {
        "title": "Performance by release", "tokens": "input tok/s", "range": "Range",
        "rss": "RSS median", "gib": "GiB", "heldout": "held-out",
        "missing": "Not measured for this release",
        "intro": "Qwen2.5-0.5B, 20 GiB, 4 vCPUs, 32 steps, and FP32 CPU LoRA. Bars show the median input throughput of new observations.",
        "scope": "Historical samples are small and the conditions differ. No speedup is proven by these observations. Releases without a fresh measurement are empty.",
        "studio": "Studio responsiveness · beta.4", "request": "One RAM edit sent seven prerequisite requests. In the same Chromium scenario, it now sends one.",
        "how": "Reproduction", "index": "Release-to-receipt index", "raw": "Raw benchmark evidence", "method": "Methodology",
    }

    def display_number(value, digits):
        number = f"{value:.{digits}f}"
        return number.replace(".", ",") if russian else number

    rows = []
    for row in history["releases"]:
        tag = html.escape(row["tag"])
        target = "releases/tag" if row["published"] else "tree"
        label = f'<a href="{REPOSITORY}/{target}/{tag}">{tag}</a>'
        note = html.escape(row["note_ru"] if russian else row["note"])
        if row["samples"]:
            value = row["tokens_s"]
            low, high = row["tokens_s_range"]
            rate = display_number(value, 1)
            interval = f"{display_number(low, 1)}–{display_number(high, 1)}"
            rss = display_number(row["rss_gib"], 2)
            values = (f'<meter min="0" max="{maximum:.6f}" value="{value:.6f}" '
                      f'aria-label="{tag}, {rate} {language["tokens"]}"></meter>'
                      f'<strong>{rate}</strong> {language["tokens"]}'
                      f'<small>{language["range"]} {interval} · n={row["samples"]} · '
                      f'{language["rss"]} {rss} {language["gib"]} · {language["heldout"]} {html.escape(row["quality"])}</small>')
        else:
            values = f'<strong>{language["missing"]}</strong>'
        rows.append(f'<article class="release-observation"><div>{label}</div>'
                    f'<div>{values}<small>{note}</small></div></article>')
    suffix = "" if russian else ".en"
    review = "проверка-нового-интерфейса" if russian else "first-run-improvements"
    return (
        '<section id="release-performance" class="block wrap">'
        '<style>#release-performance .release-observation{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);'
        'gap:.7rem;padding:1rem 0;border-bottom:1px solid currentColor}'
        '#release-performance small,#release-performance meter{display:block}'
        '#release-performance meter{width:100%;height:1rem;margin:0 0 .4rem}'
        '@media(max-width:540px){#release-performance .release-observation{grid-template-columns:1fr}}</style>'
        f'<h2>{language["title"]}</h2><p>{language["intro"]}</p><p>{language["scope"]}</p>'
        + "".join(rows) +
        f'<h3>{language["studio"]}</h3><p>{language["request"]} '
        f'<a href="{REPOSITORY}/blob/main/docs/STUDIO{suffix}.md#{review}">{language["how"]}</a>.</p>'
        f'<p><a href="{REPOSITORY}/blob/main/docs/RELEASE-PERFORMANCE.json">{language["index"]}</a> · '
        f'<a href="{REPOSITORY}/blob/main/docs/CPU-TRAINING-RESULTS.json">{language["raw"]}</a> · '
        f'<a href="{REPOSITORY}/blob/main/docs/BENCHMARKS{suffix}.md">{language["method"]}</a></p></section>'
    )


def build_language(destination, language):
    russian = language == "ru"
    directory = destination / "ru" if russian else destination
    directory.mkdir(parents=True, exist_ok=True)
    filename = "complete.ru.html" if russian else "complete.html"
    url = PUBLIC_URL + ("ru/" if russian else "")
    source = (ROOT / "presentation" / filename).read_text(encoding="utf-8")
    source = re.sub(r'href="\.\./docs/([A-Za-z0-9_.-]+\.(?:md|json))([#?][^"]*)?"', documentation_link, source)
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
    tour = 'Краткий тур' if russian else 'Guided tour'
    source = source.replace('<div class="hero-links">',
                            f'<div class="hero-links"><a href="tour/">{tour}</a>', 1)
    metadata = {
        "og:type": "website",
        "og:title": "Robot-System",
        "og:description": ("Подключите домашние и облачные машины. Запускайте модели для OpenCode и дообучайте их на CPU."
                           if russian else
                           "Connect home and cloud machines. Run models for OpenCode and fine-tune them on CPUs."),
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
    def gif_link(match):
        stem = match[1]
        if stem not in GIF_IDS:
            raise ValueError(f"Unlisted demonstration: {stem}")
        return f'href="{relative}{stem}.{language}.gif"'

    source = re.sub(r'href="\.\./docs/assets/([a-z0-9-]+)\.' + language + r'\.gif"', gif_link, source)
    training_live = f"studio-training-live.{language}"
    agent_replay = f"agent-journal-replay.{language}"
    server_panel = f"model-server-panel.{language}"
    journal_write = f"journal-write.{language}"
    cpu_replay = f"cpu-model-sql-replay.{language}"
    cluster_node = f"cluster-node32.{language}"
    cluster_flow = f"cluster-flow.{language}"
    source, found = re.subn(r'data-gif="data:image/gif;base64,[^"]+"',
                            f'data-gif="{relative}{cluster_flow}.gif"', source, count=1)
    if found != 1:
        raise ValueError("Missing cluster animation")
    hero = "studio-showcase.webp" if russian else "studio-showcase.en.webp"
    media = {**MEDIA, "hero-studio-preview": ("src", hero), "hero-model-phone": ("srcset", phone), "model-server-phone": ("srcset", phone),
             "hero-cluster-preview": ("src", cluster_node + ".png"),
             "cluster-node32-preview": ("src", cluster_node + ".png"),
             "cluster-flow-preview": ("src", cluster_flow + ".png"),
             "studio-open-main-preview": ("src", f"studio-open-main.{language}.png"),
             "studio-mcp-node-preview": ("src", f"studio-mcp-node.{language}.png"),
             "studio-service-node-preview": ("src", f"studio-service-node.{language}.png"),
             "studio-agent-activity-preview": ("src", f"studio-agent-activity.{language}.png"),
             "studio-agent-schedule-preview": ("src", f"studio-agent-schedule.{language}.png"),
             "studio-team-plan-preview": ("src", f"studio-team-plan.{language}.png"),
             "studio-team-memory-preview": ("src", f"studio-team-memory.{language}.png"),
             "studio-agent-node-preview": ("src", f"studio-agent-node.{language}.png"),
             "studio-team-status-preview": ("src", f"studio-team-status.{language}.png"),
             "studio-github-evidence-preview": ("src", f"studio-github-evidence.{language}.png"),
             "studio-agent-capacity-preview": ("src", f"studio-agent-capacity.{language}.png"),
             "studio-shared-attempt-preview": ("src", f"studio-shared-attempt.{language}.png"),
             "studio-attempt-metrics-preview": ("src", f"studio-attempt-metrics.{language}.png"),
             "studio-lease-recovery-preview": ("src", f"studio-lease-recovery.{language}.png"),
             "studio-named-worker-preview": ("src", f"studio-named-worker.{language}.png"),
             "studio-team-connection-preview": ("src", f"studio-team-connection.{language}.png"),
             "studio-cloud-review-preview": ("src", f"studio-cloud-review.{language}.png"),
             "studio-cloud-task-token-preview": ("src", f"studio-cloud-task-token.{language}.png"),
             "studio-service-network-preview": ("src", f"studio-service-network.{language}.png"),
             "studio-outside-review-bot-preview": ("src", f"studio-outside-review-bot.{language}.png"),
             "studio-signed-invitation-preview": ("src", f"studio-signed-invitation.{language}.png"),
             "studio-cloud-proposals-preview": ("src", f"studio-cloud-proposals.{language}.png"),
             "cpu-model-sql-replay": ("poster", cpu_replay + ".png"),
             "cpu-model-sql-replay-source": ("src", cpu_replay + ".mp4"),
             "journal-write-video": ("poster", journal_write + ".png"),
             "journal-write-source": ("src", journal_write + ".mp4"),
             "agent-journal-replay": ("poster", agent_replay + ".png"),
             "agent-journal-replay-source": ("src", agent_replay + ".mp4"),
             "model-server-panel-video": ("poster", server_panel + ".png"),
             "model-server-panel-source": ("src", server_panel + ".mp4"),
             "studio-training-live-replay": ("poster", training_live + ".png"),
             "studio-training-live-replay-source": ("src", training_live + ".mp4"),
             "skills-run-preview": ("src", skills), "training-resume-preview": ("src", recovery),
             "model-memory-preview": ("src", f"model-memory.{language}.png"),
             "model-client-wait-preview": ("src", f"model-client-wait.{language}.png"),
             "model-compare-preview": ("src", f"model-compare.{language}.png"),
             "model-warm-followup-preview": ("src", f"model-warm-followup.{language}.png"),
             "model-ram-planner-preview": ("src", f"model-ram-planner.{language}.png"),
             "hub-capacity-preview": ("src", f"model-hub-capacity.{language}.png"),
             "robot-x-pending-preview": ("src", f"robot-x-pending.{language}.png"),
             "studio-boot-stage-preview": ("src", f"studio-boot-stage.{language}.png"),
             "studio-training-package-preview": ("src", f"studio-training-package.{language}.png")}
    for element, (attribute, filename) in media.items():
        pattern = rf'(<[^>]+\bid="{element}"[^>]*?\s{attribute}=")data:[^"]+'
        source, found = re.subn(pattern, lambda match: match[1] + relative + filename, source, count=1)
        if found != 1:
            raise ValueError(f"Missing embedded media: {element}")
    source = source.replace("</main>", performance_section(russian) + "</main>", 1)
    (directory / "index.html").write_text(source, encoding="utf-8")


def build_tour(destination):
    source = ROOT / "presentation" / "tour"
    release = release_history()["releases"][-1]["tag"]
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-(?:preview|rc)\.[0-9]+)?", release):
        raise ValueError("Expected a release tag for the Studio download")
    link = f"{REPOSITORY}/releases/download/{release}/Viewfinder-Studio-linux-x86_64.zip"
    node = json.loads((ROOT / "docs" / "CLUSTER-NODE32-RESULTS.json").read_text(encoding="utf-8"))["node"]
    for language, directory, prefix in (
        ("en", destination / "tour", "../"),
        ("ru", destination / "ru" / "tour", "../../"),
    ):
        decimal = "," if language == "ru" else "."
        source_page = (source / f"{language}.html").read_text(encoding="utf-8")
        page = re.sub(r'href="__DOCS__([A-Za-z0-9_.-]+\.(?:md|json))([#?][^"]*)?"',
                      documentation_link, source_page)
        values = {
            "__ROOT__": prefix,
            "__STUDIO_ZIP__": link,
            "__PROJECT__": REPOSITORY,
            "__NODE_RAM__": str(node["ram_gib"]),
            "__NODE_VCPUS__": str(node["vcpus"]),
            "__TRANSFER_GIB__": f'{node["transferred_bytes"] / 2**30:.1f}'.replace(".", decimal),
            "__TRANSFER_SECONDS__": f'{node["transfer_seconds"]:.3f}'.replace(".", decimal),
            "__INSTALL_SECONDS__": f'{node["initial_install_seconds"]:.3f}'.replace(".", decimal),
        }
        for token, value in values.items():
            page = page.replace(token, value)
        if re.search(r"__[A-Z_]+__", page):
            raise ValueError(f"Unresolved tour template value in {language}")
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "index.html").write_text(page, encoding="utf-8")
    assets = destination / "tour" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for filename in ("style.css", "app.js"):
        shutil.copyfile(source / filename, assets / filename)


def build(destination):
    for language in ("en", "ru"):
        build_language(destination, language)
    build_tour(destination)
    game = ROOT / "examples" / "beaconline" / "public"
    game_page = destination / "play" / "moonward"
    game_page.mkdir(parents=True, exist_ok=True)
    for filename in ("index.html", "game.js", "style.css", "notes.html", "notes.en.html", "evidence.json"):
        shutil.copyfile(game / filename, game_page / filename)
    shutil.copytree(game / "art", game_page / "art", dirs_exist_ok=True)
    dock17 = ROOT / "examples" / "dock17" / "public"
    dock17_page = destination / "play" / "dock17"
    (dock17_page / "ru").mkdir(parents=True, exist_ok=True)
    for filename in ("index.html", "ru/index.html", "evidence.json", "app.webmanifest",
                     "ru/app.webmanifest", "sw.js", "icon-180.png", "icon-192.png", "icon-512.png"):
        shutil.copyfile(dock17 / filename, dock17_page / filename)
    if (dock17 / "assets").is_dir():
        shutil.copytree(dock17 / "assets", dock17_page / "assets", dirs_exist_ok=True)
    shutil.copyfile(ROOT / "docs/assets/robot-system.png", destination / "robot-system.png")
    shutil.copyfile(ROOT / "docs/assets/studio-update.png", destination / "studio-update.png")
    prototype = destination / "model-server"
    prototype.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "docs/model-server-preview.html", prototype / "index.html")
    image_files = {filename for _, filename in MEDIA.values()} | {"model-agent-comparison.png"}
    image_files.update(f"agent-journal-replay.{language}.{extension}"
                       for language in ("en", "ru") for extension in ("mp4", "png"))
    image_files.update(f"model-server-panel.{language}.{extension}"
                       for language in ("en", "ru") for extension in ("mp4", "png"))
    image_files.update(f"cpu-model-sql-replay.{language}.{extension}"
                       for language in ("en", "ru") for extension in ("mp4", "png"))
    image_files.update(f"cluster-node32.{language}.{extension}"
                       for language in ("en", "ru") for extension in ("png",))
    image_files.update(f"main-bot-node.{language}.png" for language in ("en", "ru"))
    image_files.update(f"cluster-maintenance.{language}.png" for language in ("en", "ru"))
    image_files.update(f"cluster-background-jobs.{language}.png" for language in ("en", "ru"))
    image_files.update(f"cluster-diagnostics.{language}.png" for language in ("en", "ru"))
    image_files.update(f"cluster-local-placement.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-open-main.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-mcp-node.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-service-node.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-agent-activity.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-agent-schedule.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-team-plan.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-team-memory.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-agent-node.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-team-status.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-github-evidence.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-agent-capacity.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-shared-attempt.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-attempt-metrics.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-lease-recovery.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-named-worker.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-team-connection.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-cloud-review.{language}.png" for language in ("en", "ru"))
    image_files.update(f"{stem}.{language}.png" for stem in ("studio-cloud-task-token", "studio-cloud-proposals", "studio-signed-invitation", "studio-outside-review-bot", "studio-service-network")
                       for language in ("en", "ru"))
    image_files.update(f"cluster-flow.{language}.{extension}"
                       for language in ("en", "ru") for extension in ("png",))
    image_files.update(f"journal-write.{language}.{extension}"
                       for language in ("en", "ru") for extension in ("mp4", "png"))
    image_files.update(f"model-server-import-phone.{language}.png" for language in ("en", "ru"))
    image_files.add("studio-showcase.en.webp")
    image_files.update(f"studio-skills.{language}.webp" for language in ("en", "ru"))
    image_files.update(f"training-resume-phone.{language}.png" for language in ("en", "ru"))
    image_files.update(f"studio-training-live.{language}.{extension}"
                       for language in ("en", "ru") for extension in ("mp4", "png"))
    image_files.update(f"{stem}.{language}.png"
                       for language in ("en", "ru")
                       for stem in ("model-memory", "model-compare", "model-warm-followup", "model-ram-planner",
                                    "studio-training-package", "studio-boot-stage", "model-client-wait", "robot-x-pending",
                                    "model-hub-capacity"))
    image_files.update({"studio-first-launch.gif", "robot-x-console-recovery.gif"})
    image_files.update(f"{stem}.{language}.gif" for stem in GIF_IDS for language in ("en", "ru"))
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
