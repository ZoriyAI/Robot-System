"""Read the approved instruction and skill files for one MCP Node profile."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re


MAX_DOCUMENT = 64 * 1024
MAX_SKILLS = 64


def profile_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value) or len(value) > 64:
        raise ValueError("Use a lowercase profile identifier of at most 64 characters.")
    return value


def positive_revision(value):
    if type(value) is not int or not 1 <= value <= 2_147_483_647:
        raise ValueError("A published revision must be a positive integer.")
    return value


def read_bytes(root, relative):
    file = root.joinpath(*relative)
    if file.resolve(strict=True) != file or not file.is_file():
        raise ValueError("Use regular files within the approved MCP profile directory.")
    with file.open("rb") as source:
        data = source.read(MAX_DOCUMENT + 1)
    if len(data) > MAX_DOCUMENT or not data:
        raise ValueError("An MCP profile document is empty or exceeds 64 KiB.")
    return data


def read_approved(root, relative, digest):
    data = read_bytes(root, relative)
    observed = sha256(data).hexdigest()
    if digest != observed:
        raise ValueError("An MCP profile document does not match its published SHA-256.")
    text = data.decode("utf-8")
    if "\x00" in text:
        raise ValueError("MCP profile documents must be plain UTF-8 text.")
    return text


@dataclass(frozen=True)
class Skill:
    name: str
    revision: int
    digest: str
    markdown: str

    def describe(self):
        return {"name": self.name, "revision": self.revision, "sha256": self.digest}


@dataclass(frozen=True)
class MCPProfile:
    project: str
    role: str
    revision: int
    digest: str
    instructions_digest: str
    instructions: str
    skills: tuple[Skill, ...]

    @classmethod
    def load(cls, directory):
        root = Path(directory).resolve(strict=True)
        raw = read_bytes(root, ("manifest.json",))
        value = json.loads(raw)
        fields = {"schema_version", "project", "role", "revision", "instructions_sha256", "skills"}
        if not isinstance(value, dict) or set(value) != fields or type(value["schema_version"]) is not int or value["schema_version"] != 1:
            raise ValueError("Use a version 1 MCP profile manifest with the required fields.")
        project = profile_id(value["project"])
        role = profile_id(value["role"])
        revision = positive_revision(value["revision"])
        instructions = read_approved(root, ("AGENTS.md",), value["instructions_sha256"])
        entries = value["skills"]
        if not isinstance(entries, list) or len(entries) > MAX_SKILLS:
            raise ValueError("An MCP profile supports up to 64 approved skills.")
        skills = {}
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != {"name", "revision", "sha256"}:
                raise ValueError("A skill entry must identify its name, revision and SHA-256.")
            name = profile_id(entry["name"])
            if name in skills:
                raise ValueError("An MCP profile can select only one revision of each skill.")
            skill_revision = positive_revision(entry["revision"])
            body = read_approved(root, ("skills", name, "SKILL.md"), entry["sha256"])
            skills[name] = Skill(name, skill_revision, entry["sha256"], body)
        return cls(project, role, revision, sha256(raw).hexdigest(), value["instructions_sha256"],
                   instructions, tuple(sorted(skills.values(), key=lambda skill: skill.name)))

    def identity(self):
        return {"project": self.project, "role": self.role, "profile_revision": self.revision, "profile_sha256": self.digest}

    def read_instructions(self):
        return {**self.identity(), "sha256": self.instructions_digest, "markdown": self.instructions}

    def list_skills(self):
        return {**self.identity(), "skills": [skill.describe() for skill in self.skills]}

    def read_skill(self, name, revision):
        revision = positive_revision(revision)
        for skill in self.skills:
            if skill.name == name and skill.revision == revision:
                return {**self.identity(), **skill.describe(), "markdown": skill.markdown}
        raise ValueError("This skill revision is unavailable in the assigned MCP profile.")

    def register(self, server):
        @server.tool()
        def cluster_instructions() -> dict:
            """Read the approved operating instructions for this cluster project and role."""
            return self.read_instructions()

        @server.tool()
        def skills_list() -> dict:
            """List the exact approved skill revisions and hashes in this profile."""
            return self.list_skills()

        @server.tool()
        def skills_read(name: str, revision: int) -> dict:
            """Read the approved SKILL.md identified by the name and revision in skills_list."""
            return self.read_skill(name, revision)
