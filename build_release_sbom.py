"""Create the CycloneDX inventory for the published Robot-System kit."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote, unquote, urlsplit

from model_server.install_guest import ARCHIVE_SHA256, DOWNLOAD, VERSION

ROOT = Path(__file__).resolve().parent
REPOSITORY = "https://github.com/ZoriyAI/Robot-System"


def scope(value):
    return {"name": "robot-system:scope", "value": value}


def wheel_components(path, profile):
    components = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        requirement, separator, digest = line.partition(" --hash=sha256:")
        if not separator or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError(f"Expected a SHA-256 lock entry in {path.name}.")
        url = None
        if " @ " in requirement:
            name, url = requirement.split(" @ ", 1)
            origin = urlsplit(url)
            wheel = unquote(Path(origin.path).name).split("-")
            if origin.scheme != "https" or len(wheel) < 5 or not wheel[-1].endswith(".whl"):
                raise ValueError(f"Expected a directly pinned wheel in {path.name}.")
            version = wheel[1]
        else:
            name, version = requirement.split("==", 1)
        key = re.sub(r"[-_.]+", "-", name.lower())
        purl = f"pkg:pypi/{key}@{quote(version, safe='.')}"
        component = {"type": "library", "name": key, "version": version, "purl": purl,
                     "bom-ref": f"{profile}:{purl}",
                     "hashes": [{"alg": "SHA-256", "content": digest}],
                     "properties": [scope(profile)]}
        if url:
            component["externalReferences"] = [{"type": "distribution", "url": url}]
        components.append(component)
    return components


def npm_components(folder, profile, cache):
    data = json.loads(subprocess.check_output(
        ["npm", "--no-audit", "--cache", cache, "--prefix", str(folder), "sbom",
         "--package-lock-only", "--sbom-format", "cyclonedx"],
        text=True, timeout=90,
    ))
    if data["bomFormat"] != "CycloneDX" or not data["components"]:
        raise ValueError(f"npm did not produce a dependency list for {profile}.")
    result = []
    for component in data["components"]:
        fields = {key: component[key] for key in ("type", "name", "version", "purl", "hashes") if key in component}
        fields["bom-ref"] = f"{profile}:{component['bom-ref']}"
        fields["properties"] = [scope(profile)]
        result.append(fields)
    return result


def release_inventory(tag):
    with TemporaryDirectory(prefix="robot-sbom-npm-") as cache:
        components = [
            *npm_components(ROOT / "presentation", "showcase build", cache),
            *npm_components(ROOT / "tests" / "browser", "browser test tooling", cache),
            *wheel_components(ROOT / "requirements-mcp-linux-x86_64.lock", "MCP SDK, Linux CPython 3.12"),
            *wheel_components(ROOT / "training" / "lora-requirements.txt", "CPU LoRA, Linux CPython 3.12"),
            {"type": "application", "name": "llama.cpp", "version": VERSION,
             "bom-ref": f"pkg:github/ggml-org/llama.cpp@{VERSION}",
             "purl": f"pkg:github/ggml-org/llama.cpp@{VERSION}",
             "hashes": [{"alg": "SHA-256", "content": ARCHIVE_SHA256}],
             "externalReferences": [{"type": "distribution", "url": DOWNLOAD}],
             "properties": [scope("Model Server, Ubuntu x86-64")]}
        ]
    components.sort(key=lambda item: item["bom-ref"])
    if len({item["bom-ref"] for item in components}) != len(components):
        raise ValueError("The inventory contains a duplicate component reference.")
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"component": {"type": "application", "name": "Robot-System", "version": tag,
                                      "bom-ref": "Robot-System",
                                      "externalReferences": [{"type": "license", "url": f"{REPOSITORY}/blob/{tag}/LICENSE"}]},
                         "properties": [{"name": "robot-system:coverage",
                                         "value": "Pinned release tooling and model runtimes. Ubuntu system packages and user-supplied model files have their own provenance."}]},
            "components": components}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?", args.tag):
        parser.error("Use a version tag such as v0.2.0-preview.1.")
    data = release_inventory(args.tag)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
