"""Manage Service Node schedules through the local user's systemd manager."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

from model_server.cluster_enrollment import save_config
from model_server.team_roles import is_worker_role
from .manager import ServiceNode
from .worker import TaskWorker


ROOT = Path(__file__).resolve().parents[1]
UNIT_MAX_BYTES = 12 * 1024
SCHEDULE_FIELDS = {"runner", "interval", "timeout", "root", "python"}


def clean_path(value):
    if not isinstance(value, str) or not re.fullmatch(r"/[^\x00-\x1f\x7f]{1,1023}", value):
        raise ValueError("schedulePath")
    return value


def unit_argument(value):
    value = value.replace("%", "%%").replace("\\", "\\\\").replace('"', '\\"')
    return '"' + value + '"'


def render_units(project, state, role, settings, *, agent_node=False):
    name = f"{project}-{role}"
    working = clean_path(settings["root"]).replace("%", "%%")
    # WorkingDirectory consumes the full value. A trailing backslash would extend the line.
    if working.endswith("\\"):
        raise ValueError("schedulePath")
    args = [
        clean_path(settings["python"]), "-B", "-m", "service_node.worker",
        "--state", clean_path(str(state)), "--role", role,
        "--runner", clean_path(settings["runner"]), "--timeout", str(settings["timeout"]),
    ]
    if agent_node:
        args.append("--agent-node")
    command = " ".join(unit_argument(value) for value in args)
    return {
        name + ".service": (
            "[Unit]\nDescription=Robot-System Service Node queue worker\n"
            "[Service]\nType=oneshot\n"
            f"WorkingDirectory={working}\nExecStart=:{command}\n"
            f"TimeoutStartSec={settings['timeout'] + 45}s\n"
            "UMask=0077\nNoNewPrivileges=yes\nStandardOutput=null\n"
        ),
        name + ".timer": (
            "[Unit]\nDescription=Robot-System Service Node worker schedule\n"
            "[Timer]\nOnActiveSec=3s\n"
            f"OnUnitInactiveSec={settings['interval']}s\nAccuracySec=1s\n"
            "[Install]\nWantedBy=timers.target\n"
        ),
    }


class WorkerSchedule:
    def __init__(self, node, unit_dir=None, *, agent_node=False):
        self.node = node
        self.agent_node = agent_node
        if unit_dir is None:
            config_home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
            if not config_home.is_absolute():
                config_home = Path.home() / ".config"
            unit_dir = config_home / "systemd" / "user"
        self.unit_dir = Path(unit_dir)

    def systemctl(self, *args):
        try:
            result = subprocess.run(["systemctl", "--user", "--no-pager", *args],
                                    check=True, capture_output=True, text=True, timeout=12)
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError("scheduleManager") from error
        return result.stdout

    def properties(self, name):
        data = self.systemctl("show", "--property=LoadState,ActiveState,UnitFileState,FragmentPath,DropInPaths,LastTriggerUSec", "--", name)
        return dict(line.split("=", 1) for line in data.splitlines() if "=" in line)

    def profile(self, role):
        if not is_worker_role(role):
            raise ValueError("scheduleRole")
        return self.node.root / f"{role}.schedule.json"

    def read_profile(self, path):
        if path.is_symlink():
            raise ValueError("scheduleConflict")
        if not path.exists():
            return {"confirmed": None, "requested": None}
        if not path.is_file() or path.stat().st_mode & 0o077 or path.stat().st_size > UNIT_MAX_BYTES:
            raise ValueError("scheduleConflict")
        try:
            value = json.loads(path.read_text())
            if not isinstance(value, dict) or set(value) != {"confirmed", "requested"}:
                raise ValueError
            for entry in value.values():
                if entry is not None and not valid_settings(entry):
                    raise ValueError
        except (TypeError, ValueError):
            raise ValueError("scheduleConflict") from None
        return value

    def check_unit_files(self, names, candidates):
        for name in names:
            path = self.unit_dir / name
            if path.is_symlink():
                raise ValueError("scheduleConflict")
            if not path.exists():
                continue
            if not path.is_file() or path.stat().st_size > UNIT_MAX_BYTES:
                raise ValueError("scheduleConflict")
            content = path.read_bytes()
            if not any(content == units.get(name, "").encode("utf-8") for units in candidates):
                raise ValueError("scheduleConflict")

    def verify_loaded(self, names):
        states = {}
        for name in names:
            info = self.properties(name)
            if (info.get("LoadState") != "loaded" or info.get("DropInPaths")
                    or info.get("FragmentPath") != str(self.unit_dir / name)):
                raise ValueError("scheduleConflict")
            states[name] = info
        return states

    def stored_units(self, config, role, profile):
        return [self.units(config, role, settings)
                for settings in profile.values() if settings is not None]

    def units(self, config, role, settings):
        name = self.node.unit_id if self.agent_node else config["project"]
        return render_units(name, self.node.root, role, settings, agent_node=self.agent_node)

    def update(self, role, runner, interval, timeout):
        self.profile(role)
        settings = {"runner": clean_path(runner), "interval": interval, "timeout": timeout,
                    "root": str(ROOT), "python": sys.executable}
        if not valid_settings(settings):
            raise ValueError("scheduleInterval")
        try:
            worker = TaskWorker(self.node, role, runner, run_timeout=timeout)
        except (OSError, ValueError):
            raise ValueError("scheduleRunner") from None
        settings["runner"] = clean_path(str(worker.runner))
        return self.activate(role, settings)

    def activate(self, role, settings=None):
        path = self.profile(role)
        with self.node.locked():
            config = self.node.load()
            profile = self.read_profile(path)
            requested = profile["requested"]
            if requested is not None and settings is not None and requested != settings:
                raise ValueError("schedulePending")
            desired = settings or requested or profile["confirmed"]
            if desired is None:
                raise ValueError("scheduleMissing")
            old_units = self.stored_units(config, role, profile)
            next_units = self.units(config, role, desired)
            # Before first ownership, an existing file must remain under its original author.
            self.check_unit_files(next_units, old_units)
            self.verify_sources_available(next_units, allow_owned=bool(old_units))
            self.unit_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            save_config(path, {"confirmed": profile["confirmed"], "requested": desired})
            for name, content in next_units.items():
                install_unit(self.unit_dir / name, content)
            self.systemctl("daemon-reload")
            self.verify_loaded(next_units)
            timer = next(name for name in next_units if name.endswith(".timer"))
            self.systemctl("enable", "--now", "--", timer)
            if profile["confirmed"] and desired != profile["confirmed"]:
                self.systemctl("restart", "--", timer)
            result = self.verify_loaded(next_units)[timer]
            if result.get("ActiveState") != "active" or result.get("UnitFileState") != "enabled":
                raise ValueError("scheduleManager")
            save_config(path, {"confirmed": desired, "requested": None})
            return self.view(role, desired, result)

    def verify_sources_available(self, units, *, allow_owned):
        for name in units:
            source = self.properties(name)
            if source.get("LoadState") == "not-found":
                continue
            if (allow_owned and source.get("FragmentPath") == str(self.unit_dir / name)
                    and not source.get("DropInPaths")):
                continue
            raise ValueError("scheduleConflict")

    def pause(self, role):
        path = self.profile(role)
        with self.node.locked():
            config = self.node.load()
            profile = self.read_profile(path)
            candidates = self.stored_units(config, role, profile)
            if not candidates:
                raise ValueError("scheduleMissing")
            names = candidates[-1].keys()
            self.check_unit_files(names, candidates)
            self.verify_sources_available(names, allow_owned=True)
            timer = next(name for name in names if name.endswith(".timer"))
            self.systemctl("disable", "--now", "--", timer)
            result = self.properties(timer)
            if result.get("ActiveState") == "active" or result.get("UnitFileState") == "enabled":
                raise ValueError("scheduleManager")
            return self.view(role, profile["requested"] or profile["confirmed"], result)

    def status(self, role):
        path = self.profile(role)
        if not self.node.config.is_file():
            return self.view(role, None)
        config = self.node.load()
        profile = self.read_profile(path)
        desired = profile["requested"] or profile["confirmed"]
        if desired is None:
            return self.view(role, None)
        candidates = self.stored_units(config, role, profile)
        names = candidates[-1].keys()
        self.check_unit_files(names, candidates)
        self.verify_sources_available(names, allow_owned=True)
        timer = next(name for name in names if name.endswith(".timer"))
        return self.view(role, desired, self.properties(timer), pending=profile["requested"] is not None)

    @staticmethod
    def view(role, settings, state=None, *, pending=False):
        state = state or {}
        return {
            "role": role, "pending": pending, "active": state.get("ActiveState") == "active",
            "settings": {key: settings[key] for key in ("interval", "runner", "timeout")} if settings else None,
            "last_check": state.get("LastTriggerUSec") or None,
        }


def valid_settings(value):
    if (not isinstance(value, dict) or set(value) != SCHEDULE_FIELDS
            or type(value["interval"]) is not int or not 15 <= value["interval"] <= 86400
            or type(value["timeout"]) is not int or not 1 <= value["timeout"] <= 3600):
        return False
    try:
        for key in ("root", "runner", "python"):
            clean_path(value[key])
    except ValueError:
        return False
    return True


def install_unit(path, content):
    if path.is_file() and path.read_text() == content:
        return
    with NamedTemporaryFile(mode="w", dir=path.parent, prefix=".robot-system-", encoding="utf-8", delete=False) as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    os.replace(file.name, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--role", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    setup = sub.add_parser("configure")
    setup.add_argument("--runner", required=True)
    setup.add_argument("--interval", type=int, default=300)
    setup.add_argument("--timeout", type=int, default=600)
    for action in ("status", "pause", "resume"):
        sub.add_parser(action)
    args = parser.parse_args()
    manager = WorkerSchedule(ServiceNode(args.state))
    try:
        if args.action == "configure":
            result = manager.update(args.role, args.runner, args.interval, args.timeout)
        elif args.action == "resume":
            result = manager.activate(args.role)
        elif args.action == "pause":
            result = manager.pause(args.role)
        else:
            result = manager.status(args.role)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Worker schedule: {error}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
