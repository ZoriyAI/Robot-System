"""Pinned GGUF library, import validation and atomic publication."""

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
from tempfile import TemporaryDirectory
from urllib.request import urlopen

if __package__:
    from . import hub_import as hub
    from .capacity import FULL_ATTENTION_MODELS, GGUF_LAYOUT_KEYS, gguf_layout, memory_profile
    from .common import CHUNK, SLUG, atomic_json, model_id, read_json
    from .engine import memory, memory_budget, model_context
else:
    import hub_import as hub
    from capacity import FULL_ATTENTION_MODELS, GGUF_LAYOUT_KEYS, gguf_layout, memory_profile
    from common import CHUNK, SLUG, atomic_json, model_id, read_json
    from engine import memory, memory_budget, model_context

DISK_RESERVE = 256 * CHUNK
KNOWN_INCOMPATIBLE = {"glm4moelite"}
LAYOUT_PROPERTIES = frozenset(f"{arch}.{suffix}" for arch in FULL_ATTENTION_MODELS for suffix in GGUF_LAYOUT_KEYS.values())


def gguf_architecture(path, allow_metadata_only=False, expected_part=None):
    architecture, _ = read_gguf_header(path, allow_metadata_only, expected_part)
    return architecture


def read_gguf_header(path, allow_metadata_only=False, expected_part=None, *, collect_layout=False):
    with path.open("rb") as source:
        size = path.stat().st_size

        def read(n):
            data = source.read(n)
            if len(data) != n:
                raise ValueError("Truncated GGUF metadata.")
            return data

        def number(fmt):
            return struct.unpack("<" + fmt, read(struct.calcsize("<" + fmt)))[0]

        def skip(n):
            if source.tell() + n > size:
                raise ValueError("Truncated GGUF metadata.")
            source.seek(n, os.SEEK_CUR)

        def string(limit):
            n = number("Q")
            if n > limit:
                raise ValueError("Invalid GGUF metadata string.")
            return read(n).decode("utf-8")

        simple = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}

        def discard(kind):
            if kind in simple:
                skip(simple[kind])
            elif kind == 8:
                skip(number("Q"))
            elif kind == 9:
                member, count = number("I"), number("Q")
                if member in simple:
                    skip(simple[member] * count)
                elif member == 8 and count <= 2_000_000:
                    for _ in range(count):
                        skip(number("Q"))
                else:
                    raise ValueError("Unsupported GGUF metadata array.")
            else:
                raise ValueError("Unsupported GGUF metadata type.")

        if read(4) != b"GGUF" or number("I") not in (2, 3):
            raise ValueError("Expected a GGUF v2 or v3 model file.")
        tensors, entries = number("Q"), number("Q")
        if entries > 65_536 or (tensors == 0 and not allow_metadata_only):
            raise ValueError("Invalid GGUF header.")
        arch = None
        split = {}
        properties = {}
        for _ in range(entries):
            key, kind = string(1024), number("I")
            if key == "general.architecture" and kind == 8:
                arch = string(128)
                if not re.fullmatch(r"[a-zA-Z0-9_.-]+", arch):
                    raise ValueError("Invalid GGUF architecture.")
                if arch in KNOWN_INCOMPATIBLE:
                    raise ValueError(f"This llama.cpp build cannot load {arch}. Use a llama.cpp GGUF export.")
                if expected_part is None and (not collect_layout or arch not in FULL_ATTENTION_MODELS):
                    return arch, None
            elif expected_part is not None and key in ("split.no", "split.count") and kind in (2, 4):
                split[key] = number("H" if kind == 2 else "I")
            elif collect_layout and key in LAYOUT_PROPERTIES:
                if kind == 4:
                    value = number("I")
                    properties[key] = value if key not in properties else None
                else:
                    discard(kind)
                    properties[key] = None
            else:
                discard(kind)
        if not arch and (expected_part is None or expected_part[0] == 0):
            raise ValueError("GGUF architecture is missing.")
        if arch and arch.lower() == "clip":
            raise hub.ImportIssue("gguf_model", "Choose a language model instead of a vision projector.")
        if expected_part is not None:
            index, count = expected_part
            defaults = {"split.no": 0, "split.count": 1} if count == 1 else {}
            if (split.get("split.no", defaults.get("split.no")),
                split.get("split.count", defaults.get("split.count"))) != (index, count):
                raise hub.ImportIssue("gguf_parts", "The GGUF header does not match the complete model parts. Select the full model.")
        if tensors and expected_part is not None:
            read(24)  # A nonempty GGUF must contain a tensor table after its metadata.
        return arch, gguf_layout(arch, properties)


def copy_weight(source, target, size, advance, expected=None):
    hasher = hashlib.sha256()
    remaining = size
    with target.open("xb") as output:
        while remaining:
            chunk = source.read(min(remaining, CHUNK))
            if not chunk:
                raise hub.ImportIssue("gguf_incomplete", "GGUF transfer ended before the declared file size. Retry the transfer.")
            output.write(chunk)
            hasher.update(chunk)
            remaining -= len(chunk)
            advance(len(chunk))
        output.flush()
        os.fsync(output.fileno())
    actual = hasher.hexdigest()
    if expected and actual != expected:
        raise hub.ImportIssue("gguf_digest", "GGUF SHA-256 does not match the expected file.")
    return actual


class ModelLibrary:
    def __init__(self, folder, catalog, update, progress):
        self.lib = folder
        self.lib.mkdir(exist_ok=True)
        self.catalog = {row["id"]: row for row in read_json(catalog)}
        self.update = update
        self.progress = progress

    def installed_models(self):
        return [read_json(folder / "manifest.json") for folder in sorted(self.lib.iterdir())
                if SLUG.fullmatch(folder.name) and (folder / "manifest.json").is_file()]

    def installed(self, ident):
        path = self.lib / model_id(ident) / "manifest.json"
        if not path.is_file():
            raise ValueError("Download or upload this model first.")
        return read_json(path)

    def for_launch(self, ident):
        model = self.installed(ident)
        if "kv_layout" in model or model.get("architecture") not in tuple(FULL_ATTENTION_MODELS):
            return model
        # Older manifests already have a verified local path and file size.
        # Read the first part on demand. A missing or changed file still goes
        # through the existing activation checks and conservative estimate.
        try:
            entry = model["files"][0]
            if Path(entry["name"]).name != entry["name"]:
                return model
            path = self.lib / ident / entry["name"]
            if path.is_symlink() or path.stat().st_size != entry["bytes"]:
                return model
            arch, layout = read_gguf_header(path, allow_metadata_only=len(model["files"]) > 1, collect_layout=True)
        except (OSError, TypeError, KeyError, IndexError, ValueError):
            return model
        if arch == model["architecture"] and layout is not None:
            return {**model, "kv_layout": layout}
        return model

    def resources(self, size, context, sample, layout=None, cache_type="f16"):
        stats, cap, disk = sample
        profile = memory_profile(size, context, layout, cache_type)
        estimate = profile["estimated"]
        budget = memory_budget(cap, stats["MemAvailable"])
        max_budget = memory_budget(cap, stats["MemTotal"])
        return {"disk": {"required": size + DISK_RESERVE, "available": disk, "fits": size + DISK_RESERVE <= disk},
                "ram": {**profile, "available": stats["MemAvailable"], "budget": budget,
                        "cap": max_budget, "context": context,
                        "fit": "ready" if estimate <= budget else "recheck" if estimate <= max_budget else "short"}}

    def preview(self, body, engine_cap):
        context = model_context(body.get("context", 8192))
        cache_type = body.get("kv_cache", "f16")
        if cache_type not in ("f16", "q8_0"):
            raise ValueError("Choose F16 or Q8 context cache.")
        source = body.get("source")
        if source == "hub":
            items = hub.inspect_link(body.get("url"))
        elif source == "catalog":
            ident = model_id(body.get("id"))
            if ident not in self.catalog:
                raise ValueError("Choose a model from the pinned catalog.")
            items = [self.catalog[ident]]
        elif source == "installed":
            items = [self.for_launch(body.get("id"))]
        elif source == "file":
            name = hub.upload_identity(body.get("name"))
            size = body.get("bytes")
            if type(size) is not int or not 24 < size <= hub.MAX_WEIGHT_BYTES:
                raise hub.ImportIssue("file_size", "Choose a nonempty GGUF model file up to 1 TiB.")
            items = [{"id": model_id(body.get("id")), "name": name, "bytes": size, "parts": 1}]
        else:
            raise ValueError("Choose the catalog, a model link or a GGUF file.")
        stats = memory()
        sample = stats, engine_cap(stats), shutil.disk_usage(self.lib).free
        existing = {model["id"] for model in self.installed_models()}
        variants = []
        for item in items:
            label = {key: item[key] for key in ("id", "name", "bytes", "repo", "revision", "url", "file") if key in item}
            label.update(parts=item.get("parts", len(item.get("files", ()))), stored=item["id"] in existing,
                         **self.resources(item["bytes"], context, sample, item.get("kv_layout"), cache_type))
            variants.append(label)
        return {"variants": variants}

    @contextmanager
    def stage(self, ident, size):
        if (self.lib / ident).exists():
            raise hub.ImportIssue("already_stored", "This model is already in the library.")
        if size + DISK_RESERVE > shutil.disk_usage(self.lib).free:
            raise hub.ImportIssue("disk_space", "The guest disk has too little free space. Free space or choose a smaller GGUF.")
        with TemporaryDirectory(prefix=f".incoming-{ident}-", dir=self.lib) as stage:
            self.update(phase="transfer")
            yield Path(stage)

    def register(self, stage, item, files):
        self.update(phase="verify")
        if item.get("source") in ("hub", "file"):
            headers = [read_gguf_header(stage / file["name"], allow_metadata_only=len(files) > 1,
                                        expected_part=(index, len(files)), collect_layout=index == 0)
                       for index, file in enumerate(files)]
            types = {header[0] for header in headers}
            types.discard(None)  # llama.cpp stores architecture metadata in the first shard only.
            if len(types) != 1:
                raise hub.ImportIssue("gguf_parts", "The GGUF parts describe different model architectures.")
            arch = types.pop()
            layout = headers[0][1]
        else:
            arch, layout = read_gguf_header(stage / files[0]["name"], allow_metadata_only=len(files) > 1,
                                           collect_layout=True)
        manifest = {key: item[key] for key in ("id", "name", "bytes")}
        manifest.update(files=files, architecture=arch, kv_layout=layout)
        manifest.update({key: item[key] for key in ("repo", "revision", "source") if key in item})
        atomic_json(stage / "manifest.json", manifest)
        self.sync_directory(stage)
        stage.rename(self.lib / item["id"])
        self.sync_directory(self.lib)

    @staticmethod
    def sync_directory(directory):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def download_item(self, item):
        with self.stage(item["id"], item["bytes"]) as stage:
            files = []
            for entry in item["files"]:
                name = Path(entry["path"]).name
                if item.get("source") == "ollama":
                    url = f"https://registry.ollama.ai/v2/{item['repo']}/blobs/sha256:{entry['sha256']}"
                    response = urlopen(url, timeout=45)
                else:
                    response = hub.open_weight(item["repo"], item["revision"], entry["path"])
                with response as source:
                    sha = copy_weight(source, stage / name, entry["bytes"], self.progress, entry["sha256"])
                    if source.read(1):
                        raise ValueError("The model registry returned extra data beyond the GGUF manifest.")
                files.append({"name": name, "bytes": entry["bytes"], "sha256": sha})
            self.register(stage, item, files)

    def download(self, ident):
        self.download_item(self.catalog[ident])

    def download_link(self, url, ident):
        self.update(phase="inspect")
        item, = hub.inspect_link(url)
        if item["id"] != ident:
            raise hub.ImportIssue("hub_changed", "The selected model changed. Check the link again before adding it.")
        self.update(total=item["bytes"])
        self.download_item(item)

    def upload(self, ident, source, size, expected, name=None):
        with self.stage(ident, size) as stage:
            sha = copy_weight(source, stage / "model.gguf", size, self.progress, expected)
            item = {"id": ident, "name": name or ident, "bytes": size, "source": "file"}
            self.register(stage, item, [{"name": "model.gguf", "bytes": size, "sha256": sha}])
