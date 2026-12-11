"""Resolve public Hugging Face GGUF links to immutable, verified transfer plans."""

from http.client import HTTPException
from pathlib import PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import hashlib
import json
import re

HUB = "huggingface.co"
DELIVERY = {HUB, "us.aws.cdn.hf.co", "cas-bridge.xethub.hf.co", "cdn-lfs.huggingface.co", "cdn-lfs.hf.co",
            "cdn-lfs-us-1.huggingface.co", "cdn-lfs-eu-1.huggingface.co",
            "cdn-lfs-us-1.hf.co", "cdn-lfs-eu-1.hf.co"}
REPO_PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}")
REVISION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./-]{0,159}")
COMMIT = re.compile(r"[a-f0-9]{40}")
SHA256 = re.compile(r"[a-f0-9]{64}")
SHARD = re.compile(r"(.+)-(\d{5})-of-(\d{5})\.gguf", re.I)
MAX_WEIGHT_BYTES = 1024**4
MAX_METADATA = 2 * 1024**2
GGUF_PREFIX_BYTES = 64 * 1024


class ImportIssue(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def file_path(value):
    return (isinstance(value, str) and 0 < len(value) <= 480 and
            all(part not in ("", ".", "..") and len(part.encode()) <= 180 and part.isprintable()
                and not any(c in part for c in "\\?#") for part in value.split("/")))


def model_file(path):
    if not file_path(path) or not path.lower().endswith(".gguf"):
        return False
    return "mmproj" not in PurePosixPath(path).name.lower()


def repo_id(repo):
    if not isinstance(repo, str):
        return False
    parts = repo.split("/")
    return len(parts) == 2 and all(REPO_PART.fullmatch(part) and not part.endswith((".", "-"))
                                   for part in parts)


def allowed_url(url, hosts):
    parts = urlsplit(url)
    return (parts.scheme == "https" and parts.hostname in hosts and parts.port in (443, None)
            and parts.username is None and parts.password is None)


def parse_link(value):
    error = ImportIssue("hub_link", "Paste a public Hugging Face model page or a GGUF file link.")
    if not isinstance(value, str) or not 1 <= len(value) <= 2048 or not value.isprintable():
        raise error
    try:
        if not allowed_url(value, {HUB}):
            raise error
        parsed = urlsplit(value)
        raw = parsed.path.removeprefix("/").removesuffix("/").split("/")
        parts = [unquote(part, errors="strict") for part in raw]
    except ValueError as exc:
        raise error from exc
    if parsed.query not in ("", "download=true", "download=1") or parsed.fragment:
        raise error
    repo = "/".join(parts[:2])
    if any("/" in part for part in parts[:2]) or not repo_id(repo):
        raise error
    if len(parts) == 2:
        return repo, "main", "", ""
    if len(parts) < 3 or parts[2] not in ("tree", "blob", "resolve") or len(parts) < 4:
        raise error
    revision = parts[3]
    if not REVISION.fullmatch(revision) or any(p in ("", ".", "..") for p in revision.split("/")):
        raise error
    path = "/".join(parts[4:])
    if any("/" in part for part in parts[4:]) or (path and not file_path(path)):
        raise error
    if parts[2] == "tree":
        return repo, revision, "", path
    if not model_file(path):
        raise ImportIssue("gguf_model", "Choose a standalone or complete split language model in GGUF format.")
    return repo, revision, path, ""


class TrustedRedirect(HTTPRedirectHandler):
    max_redirections = 4

    def __init__(self, hosts, prefix=None):
        self.hosts = hosts
        self.prefix = prefix

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            safe = allowed_url(newurl, self.hosts)
        except ValueError:
            safe = False
        if not safe or (self.prefix and not urlsplit(newurl).path.startswith(self.prefix)):
            raise ImportIssue("hub_destination", "Hugging Face returned an unsupported download destination.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def hub_file(repo, revision, path):
    return f"https://{HUB}/{repo}/resolve/{revision}/{quote(path)}"


def open_weight(repo, revision, path, *, offset=0):
    headers = {"Accept-Encoding": "identity"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    try:
        request = Request(hub_file(repo, revision, path), headers=headers)
        return build_opener(TrustedRedirect(DELIVERY)).open(request, timeout=45)
    except (URLError, OSError) as exc:
        raise ImportIssue("hub_transfer", "Hugging Face could not deliver the GGUF. Check the guest connection and retry.") from exc


def read_weight_prefix(repo, revision, path, size):
    limit = min(size, GGUF_PREFIX_BYTES)
    headers = {"Accept-Encoding": "identity", "Range": f"bytes=0-{limit - 1}"}
    try:
        request = Request(hub_file(repo, revision, path), headers=headers)
        with build_opener(TrustedRedirect(DELIVERY)).open(request, timeout=10) as response:
            length = response.headers.get("Content-Length")
            encoded = response.headers.get("Content-Encoding", "identity").casefold()
            expected_range = f"bytes 0-{limit - 1}/{size}"
            if (response.status != 206 or encoded != "identity"
                    or response.headers.get("Content-Range") != expected_range
                    or (length is not None and length != str(limit))):
                raise ImportIssue("hub_range", "The source did not return the requested GGUF header range.")
            data = response.read(limit + 1)
    except (OSError, HTTPException) as exc:
        raise ImportIssue("hub_transfer", "Hugging Face could not deliver the GGUF header.") from exc
    if len(data) != limit:
        raise ImportIssue("hub_range", "The source returned an incomplete GGUF header range.")
    return data


def verify_weight_response(source, size, offset):
    length = source.headers.get("Content-Length")
    encoding = source.headers.get("Content-Encoding", "identity").casefold()
    expected_range = f"bytes {offset}-{size - 1}/{size}" if offset else ""
    actual_range = source.headers.get("Content-Range", "").casefold()
    if (source.status != (206 if offset else 200) or actual_range != expected_range
            or encoding != "identity" or (length is not None and length != str(size - offset))):
        raise ImportIssue("hub_range", "The download server returned an unexpected range or file size. Check the link and retry.")


def read_metadata(repo, revision):
    url = f"https://{HUB}/api/models/{repo}/revision/{quote(revision, safe='')}?blobs=true"
    try:
        with build_opener(TrustedRedirect({HUB}, "/api/models/")).open(url, timeout=12) as source:
            raw = source.read(MAX_METADATA + 1)
    except HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise ImportIssue("hub_public", "The model was not found or requires Hugging Face access.") from exc
        raise ImportIssue("hub_unavailable", "Hugging Face is unavailable. Try the link again in a moment.") from exc
    except OSError as exc:
        raise ImportIssue("hub_unavailable", "Hugging Face is unavailable. Check the guest connection and retry.") from exc
    if len(raw) > MAX_METADATA:
        raise ImportIssue("hub_metadata", "The repository metadata is too large. Choose a smaller model repository.")
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ImportIssue("hub_metadata", "Hugging Face did not return usable file metadata.") from exc
    if not isinstance(data, dict):
        raise ImportIssue("hub_metadata", "Hugging Face did not return usable file metadata.")
    return data


def upload_identity(name):
    if not model_file(name) or "/" in name:
        raise ImportIssue("gguf_model", "Choose a standalone language model in GGUF format.")
    if SHARD.fullmatch(name):
        raise ImportIssue("gguf_split_upload", "Use a Hugging Face link to import all parts of a split GGUF model.")
    return name[:-5]


def weight_entry(row):
    lfs = row.get("lfs")
    size = row.get("size")
    sha = lfs.get("sha256") if isinstance(lfs, dict) else None
    if (type(size) is not int or not 24 < size <= MAX_WEIGHT_BYTES or
            not isinstance(sha, str) or not SHA256.fullmatch(sha) or lfs.get("size") != size):
        return None
    return {"path": row["rfilename"], "sha256": sha, "bytes": size}


def select_variants(data, selected="", directory=""):
    repo, revision, siblings = data.get("id"), data.get("sha"), data.get("siblings")
    if data.get("private") or data.get("gated"):
        raise ImportIssue("hub_public", "The model requires Hugging Face access. Upload an authorized local file instead.")
    if not (repo_id(repo) and isinstance(revision, str) and COMMIT.fullmatch(revision) and isinstance(siblings, list)):
        raise ImportIssue("hub_metadata", "Hugging Face did not return an immutable revision and file manifest.")
    groups = {}
    for row in siblings:
        path = row.get("rfilename") if isinstance(row, dict) else None
        if not model_file(path) or (directory and not path.startswith(directory + "/")):
            continue
        shard = SHARD.fullmatch(path)
        key = (shard[1], int(shard[3])) if shard else (path[:-5], 1)
        index = int(shard[2]) if shard else 1
        if key[1] != 1 and (not 2 <= key[1] <= 128 or not 1 <= index <= key[1]):
            continue
        files = groups.setdefault((key, bool(shard)), {})
        files[index] = (path, weight_entry(row) if index not in files else None)
    variants = []
    for ((label, parts), _), files in sorted(groups.items()):
        if selected and not any(path == selected for path, entry in files.values()):
            continue
        if set(files) != set(range(1, parts + 1)) or not all(entry for path, entry in files.values()):
            continue
        entries = [files[index][1] for index in sorted(files)]
        if (size := sum(item["bytes"] for item in entries)) > MAX_WEIGHT_BYTES:
            continue
        first = entries[0]["path"]
        slug = re.sub(r"[^a-z0-9]+", "-", PurePosixPath(label).name.lower()).strip("-")[:42] or "gguf"
        key = hashlib.sha256(f"{repo}\n{revision}\n{first}".encode()).hexdigest()[:12]
        variants.append({"id": f"{slug}-{key}", "name": PurePosixPath(label).name, "bytes": size,
                         "files": entries, "repo": repo, "revision": revision, "source": "hub",
                         "url": hub_file(repo, revision, first), "file": first, "parts": parts})
    if not variants:
        raise ImportIssue("hub_no_gguf", "No complete GGUF model with verified file sizes and SHA-256 was found.")
    if len(variants) > 160:
        raise ImportIssue("hub_metadata", "This repository has many model files. Paste a link to one GGUF variant.")
    return variants


def inspect_link(value):
    repo, revision, selected, directory = parse_link(value)
    data = read_metadata(repo, revision)
    if COMMIT.fullmatch(revision) and data.get("sha") != revision:
        raise ImportIssue("hub_metadata", "Hugging Face did not return the requested revision.")
    return select_variants(data, selected, directory)
