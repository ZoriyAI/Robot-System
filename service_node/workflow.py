"""Submit an operator-approved project plan to the native Service Node queue."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from uuid import UUID

from .manager import ServiceNode


MAX_PLAN_BYTES = 32768
MAX_ASSIGNMENTS = 8
MAX_PATHS = 16


def required_text(value, name, maximum):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum:
        raise ValueError(f"Provide {name} between 1 and {maximum} characters.")
    return value.strip()


def git_path(value):
    if not isinstance(value, str) or not re.fullmatch(r"[^\x00-\x1f\x7f\\]{1,240}", value):
        raise ValueError("Use a repository-relative path up to 240 characters.")
    path = PurePosixPath(value)
    if (path.is_absolute() or not path.parts or any(part in (".git", "..") for part in path.parts)
            or path.parts[0] == ".runs"):
        raise ValueError("Paths must stay inside the Git worktree.")
    return str(path)


def assignments_overlap(first, second):
    return any(a.is_relative_to(b) or b.is_relative_to(a)
               for a in map(PurePosixPath, first) for b in map(PurePosixPath, second))


def prepare_plan(value):
    if not isinstance(value, dict) or set(value) != {"request_id", "title", "outcome", "tasks"}:
        raise ValueError("Provide a request ID, team goal, expected outcome and task list.")
    request_id = str(UUID(required_text(value["request_id"], "a request ID", 36)))
    goal = required_text(value["title"], "a team goal", 160)
    outcome = required_text(value["outcome"], "the team outcome", 2800)
    assignments = value["tasks"]
    if not isinstance(assignments, list) or not 2 <= len(assignments) <= MAX_ASSIGNMENTS:
        raise ValueError(f"Provide between two and {MAX_ASSIGNMENTS} tasks.")
    items = []
    dependencies = []
    for index, entry in enumerate(assignments, start=1):
        if not isinstance(entry, dict) or set(entry) != {"title", "outcome", "paths"}:
            raise ValueError("Each task needs a title, expected outcome and editable paths.")
        label = required_text(entry["title"], "a task title", 160)
        result = required_text(entry["outcome"], "the task outcome", 3000)
        paths = entry["paths"]
        if not isinstance(paths, list) or len(paths) > MAX_PATHS:
            raise ValueError(f"List at most {MAX_PATHS} editable paths per task.")
        paths = sorted({git_path(path) for path in paths})
        description = result + "\n\nGit worktree paths allowed for edits:\n"
        description += "\n".join(f"- {path}" for path in paths) if paths else "Read-only task. No file edits."
        if len(description) > 3000:
            raise ValueError("Keep each task outcome and its editable paths within 3,000 characters.")
        current = {"ref": f"task-{index}", "title": label, "description": description, "paths": paths}
        for earlier in items:
            if assignments_overlap(earlier["paths"], paths):
                dependencies.append({"from": earlier["ref"], "to": current["ref"], "type": "blocks", "unblockAt": "terminal"})
        items.append(current)
    body = {"title": goal, "outcome": outcome, "items": items, "dependencies": dependencies}
    digest = sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return {"request_id": request_id, "sha256": digest, **body}


def submit_plan(node, plan):
    with node.locked():
        config = node.load()
        project = config["project"]
        root_description = f"Plan SHA-256: {plan['sha256']}\n\n{plan['outcome']}"
        review_refs = {edge["from"] for edge in plan["dependencies"]}
        approvals = {
            task["ref"]: {"ref": "approval-" + task["ref"], "type": "task",
                          "title": "Approve: " + task["title"][:150],
                          "description": f"Operator approval for {task['ref']}. Review its exact commit and evidence.",
                          "tags": [project + "-approval"],
                          "properties": {"robotSystem": {"approval_for": task["ref"]}}}
            for task in plan["items"] if task["ref"] in review_refs
        }
        gates = [{"from": ref, "to": gate["ref"], "type": "blocks", "unblockAt": "terminal"}
                 for ref, gate in approvals.items()]
        gates += [{**edge, "from": approvals[edge["from"]]["ref"]} for edge in plan["dependencies"]]
        operation = {
            "op": "create_tree",
            "idempotencyKey": plan["request_id"],
            "root": {"type": "project", "title": plan["title"], "description": root_description, "tags": [project],
                     "properties": {"robotSystem": {"plan": 1, "sha256": plan["sha256"],
                         "dependencies": [[edge["from"], edge["to"]] for edge in plan["dependencies"]]}}},
            "children": [
                {"ref": task["ref"], "title": task["title"], "description": task["description"],
                 "type": "task", "tags": [project],
                 "properties": {"robotSystem": {"ref": task["ref"], "paths": task["paths"]}}}
                for task in plan["items"]
            ] + list(approvals.values()),
            "deps": gates,
        }
        result = node.task_operation(config, "operator", "items_write", {"ops": [operation], "atomic": True})
        records = result.get("results", [])
        if len(records) != 1 or records[0].get("ok") is not True:
            raise ValueError("The task service did not verify the team plan.")
        created = records[0]
        root_id = str(UUID(created["id"]))
        root = node.task_operation(config, "viewer", "items_read", {"select": "get", "itemId": root_id})
        if root.get("id") != root_id or root.get("description") != root_description:
            raise ValueError("This request ID is already associated with a different team plan.")
        ids = {row["ref"]: str(UUID(row["id"])) for row in created.get("items", [])}
        expected = {"root", *(item["ref"] for item in plan["items"]), *(gate["ref"] for gate in approvals.values())}
        if set(ids) != expected or ids["root"] != root_id or len(set(ids.values())) != len(ids):
            raise ValueError("The task service returned different plan members.")
        confirmed = {(edge["fromRef"], edge["toRef"], edge["type"], edge.get("unblockAt"))
                     for edge in created.get("deps", [])}
        declared = {(edge["from"], edge["to"], edge["type"], edge["unblockAt"]) for edge in gates}
        if confirmed != declared:
            raise ValueError("The task service returned different dependency gates.")
        return {
            "id": root_id, "project": project, "plan_sha256": plan["sha256"],
            "tasks": [{"id": ids[item["ref"]], "ref": item["ref"], "title": item["title"], "paths": item["paths"]}
                      for item in plan["items"]],
            "approvals": [{"id": ids[gate["ref"]], "after_task_id": ids[ref], "task_ref": ref}
                          for ref, gate in approvals.items()],
            "dependencies": [{"from": ids[edge["from"]], "to": ids[edge["to"]],
                              "approval_id": ids[approvals[edge["from"]]["ref"]], "unblock_at": edge["unblockAt"]}
                             for edge in plan["dependencies"]],
        }


def plan_item(node, config, item_id):
    value = node.task_operation(config, "operator", "items_read", {"select": "get", "itemId": item_id})
    identity = str(UUID(value.get("id", "")))
    short = len(item_id) == 8 and UUID(identity).hex.startswith(item_id)
    if identity != item_id and not short:
        raise ValueError("The task service returned a different item.")
    return value


def plan_properties(item):
    value = item.get("properties")
    if isinstance(value, str):
        value = json.loads(value)
    properties = value.get("robotSystem") if isinstance(value, dict) else None
    if not isinstance(properties, dict):
        raise ValueError("The task service did not return the team plan metadata.")
    return properties


def read_plan(node, plan_id):
    plan_id = str(UUID(required_text(plan_id, "the plan ID", 36)))
    with node.locked():
        config = node.load()
        project = config["project"]
        root = plan_item(node, config, plan_id)
        info = plan_properties(root)
        if root.get("tags") != [project] or info.get("plan") != 1:
            raise ValueError("This project does not identify a Robot-System team plan.")
        listing = node.task_operation(config, "operator", "items_read",
                                      {"select": "list", "parentId": plan_id, "limit": MAX_ASSIGNMENTS * 2})
        tasks, approvals = {}, {}
        for child in listing["items"]:
            item = plan_item(node, config, child["id"])
            if item.get("parentId") != plan_id:
                raise ValueError("The task service returned an item from a different plan.")
            properties = plan_properties(item)
            if item.get("tags") == [project] and "ref" in properties:
                ref = properties["ref"]
                tasks[ref] = {"id": item["id"], "ref": ref, "title": item["title"],
                              "paths": properties["paths"], "role": item["role"]}
            if item.get("tags") == [project + "-approval"] and "approval_for" in properties:
                approval = {"id": item["id"], "role": item["role"]}
                if item["role"] == "terminal":
                    history = node.task_operation(config, "operator", "items_read",
                                                  {"select": "history", "itemId": item["id"], "limit": 1})
                    recent = next(iter(history["items"]), {})
                    if recent.get("toRole") != "terminal" or not recent.get("summary"):
                        raise ValueError("The task service did not return the original approval evidence.")
                    approval["evidence"] = recent["summary"]
                approvals[properties["approval_for"]] = approval
        for ref, approval in approvals.items():
            approval.update(task_ref=ref, after_task_id=tasks[ref]["id"])
        dependencies = [{"from": tasks[before]["id"], "to": tasks[after]["id"],
                         "approval_id": approvals[before]["id"], "unblock_at": "terminal"}
                        for before, after in info["dependencies"]]
        return {"id": plan_id, "title": root["title"], "project": project, "plan_sha256": info["sha256"],
                "tasks": [tasks[ref] for ref in sorted(tasks)], "approvals": list(approvals.values()),
                "dependencies": dependencies}


def approve_plan_task(node, plan_id, task_id, approval_id, evidence):
    plan_id, task_id, approval_id = (str(UUID(required_text(value, "an item ID", 36)))
                                    for value in (plan_id, task_id, approval_id))
    evidence = required_text(evidence, "the evidence you reviewed", 1200)
    with node.locked():
        config = node.load()
        project = config["project"]
        plan = plan_item(node, config, plan_id)
        task = plan_item(node, config, task_id)
        approval = plan_item(node, config, approval_id)
        task_ref = plan_properties(task).get("ref")
        approval_for = plan_properties(approval).get("approval_for")
        if (plan_properties(plan).get("plan") != 1
                or task.get("parentId") != plan_id or approval.get("parentId") != plan_id
                or plan.get("tags") != [project] or task.get("tags") != [project]
                or approval.get("tags") != [project + "-approval"] or not task_ref or task_ref != approval_for):
            raise ValueError("The task and approval do not belong to the same team plan.")
        if task.get("role") not in ("work", "terminal") or approval.get("role") not in ("queue", "work", "terminal"):
            raise ValueError("Review a task that has started before approving dependent work.")
        if approval["role"] == "terminal":
            if task["role"] != "terminal":
                raise ValueError("The approval and task states disagree.")
            return {"id": plan_id, "task_id": task_id, "approval_id": approval_id, "approved": True}
        ops = []
        if task["role"] == "work":
            ops.append({"op": "transition", "itemId": task_id, "trigger": "start", "summary": evidence})
        if approval["role"] == "queue":
            ops.append({"op": "transition", "itemId": approval_id, "trigger": "start"})
        ops.append({"op": "transition", "itemId": approval_id, "trigger": "start", "summary": evidence})
        outcome = node.task_operation(config, "operator", "advance", {"ops": ops, "atomic": True})
        records = outcome.get("results", [])
        if (len(records) != len(ops) or any(result.get("ok") is not True for result in records)
                or records[-1].get("newRole") != "terminal"):
            raise ValueError("The task service did not verify the approval.")
        return {"id": plan_id, "task_id": task_id, "approval_id": approval_id, "approved": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="JSON team plan")
    parser.add_argument("--state", type=Path)
    parser.add_argument("--check", action="store_true", help="Preview the native dependencies without writing to the queue")
    args = parser.parse_args()
    try:
        with args.plan.open("rb") as source:
            raw = source.read(MAX_PLAN_BYTES + 1)
        if len(raw) > MAX_PLAN_BYTES:
            raise ValueError("The plan exceeds 32 KiB.")
        plan = prepare_plan(json.loads(raw))
        if not args.check:
            if args.state is None:
                raise ValueError("Provide the private Service Node state directory.")
            plan = submit_plan(ServiceNode(args.state), plan)
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Team plan: {error}\n")


if __name__ == "__main__":
    main()
