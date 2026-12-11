"""Read and append Robot X journal records without modifying the source disk."""

import hashlib
import re
import struct

RECORD_BYTES = 512
STATE_SECTORS = 1024
LEGACY_STATE_BYTES = 128 * RECORD_BYTES
LEGACY_FULL_STATE_BYTES = STATE_SECTORS * RECORD_BYTES
STATE_BYTES = (1 + 2 * STATE_SECTORS) * RECORD_BYTES
VALID_STATE_SIZES = (LEGACY_STATE_BYTES, LEGACY_FULL_STATE_BYTES, STATE_BYTES)
TASK, DONE, NOTE, SESSION, CHECKLIST_VERSION = range(1, 6)
MAGIC = b"RBTLOG01"
CURRENT_MAGIC = b"RBTLOG02"
HEADER = struct.Struct("<8sIIHBB")
EMPTY = bytes(RECORD_BYTES)
FORMAT_SECTOR = CURRENT_MAGIC.ljust(RECORD_BYTES, b"\0")


def checksum(data):
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return value


def record(sequence, kind, payload, *, magic=MAGIC):
    if not 1 <= len(payload) <= 119 or any(byte < 32 or byte == 127 for byte in payload):
        raise ValueError("Journal labels require 1–119 UTF-8 bytes without control characters")
    data = bytearray(HEADER.pack(magic, sequence, 0, len(payload), kind, 0))
    data.extend(payload.ljust(RECORD_BYTES - HEADER.size, b"\0"))
    struct.pack_into("<I", data, 12, checksum(data))
    return data


def checklist_records(contents, instructions, start=0):
    records = []
    for number, line in enumerate(contents.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        match = re.fullmatch(r"- \[([ xX])\] (.+)", line)
        if not match:
            raise ValueError(f"{instructions}:{number}: expected '- [ ] Task' or '- [x] Task'")
        task_id = start + len(records) + 1
        records.append(record(task_id, TASK, match[2].encode()))
        if match[1] != " ":
            records.append(record(task_id + 1, DONE, str(task_id).encode()))
    return records


def write_disk(path, records):
    if len(records) > STATE_SECTORS:
        raise ValueError("The checklist and previous records do not fit on the new disk")
    with path.open("xb") as stream:
        stream.write(FORMAT_SECTOR)
        for index, raw in enumerate(records, 1):
            _, _, _, length, kind, _ = HEADER.unpack_from(raw)
            updated = record(index, kind, raw[HEADER.size:HEADER.size + length], magic=CURRENT_MAGIC)
            stream.write(updated)
            stream.write(updated)
        stream.truncate(STATE_BYTES)


def decode(raw, sequence, magic):
    if raw == EMPTY:
        return None
    version, stored_sequence, stored_checksum, length, kind, reserved = HEADER.unpack_from(raw)
    if stored_checksum != checksum(raw[:12] + b"\0\0\0\0" + raw[16:]):
        return False
    payload = raw[HEADER.size:HEADER.size + length]
    if (version != magic or stored_sequence != sequence or kind not in range(TASK, CHECKLIST_VERSION + 1)
            or reserved or not 1 <= length <= 119 or raw[HEADER.size + length] != 0
            or any(byte < 32 or byte == 127 for byte in payload)):
        raise ValueError(f"Journal record {sequence} failed validation")
    return kind, payload, raw


def load_records(source):
    return parse_records(source.read_bytes())


def parse_records(data):
    if len(data) not in VALID_STATE_SIZES:
        raise ValueError("Unsupported source disk size")
    result = []
    pending = set()
    mirrored = len(data) == STATE_BYTES
    if mirrored and data[:RECORD_BYTES] != FORMAT_SECTOR:
        raise ValueError("Unsupported or damaged RBTLOG02 header")
    first = RECORD_BYTES if mirrored else 0
    stride = 2 * RECORD_BYTES if mirrored else RECORD_BYTES
    magic = CURRENT_MAGIC if mirrored else MAGIC
    for sequence, offset in enumerate(range(first, len(data), stride), 1):
        raw = data[offset:offset + RECORD_BYTES]
        primary = decode(raw, sequence, magic)
        if mirrored:
            backup = decode(data[offset + RECORD_BYTES:offset + stride], sequence, magic)
            if primary and backup and primary != backup:
                raise ValueError(f"Journal record {sequence} has conflicting copies")
            if primary is False and backup is None:
                primary = None
            else:
                primary = primary or backup
        if primary is False:
            raise ValueError(f"Journal record {sequence} failed validation")
        if primary is None:
            end = offset + stride
            if data.count(0, end) != len(data) - end:
                raise ValueError("Journal has records after a blank or interrupted slot")
            break
        kind, payload, raw = primary
        if kind == TASK:
            pending.add(sequence)
        elif kind == DONE:
            if not payload.isdigit() or len(payload) > 4 or int(payload) not in pending:
                raise ValueError(f"Journal record {sequence} completes an invalid task")
            pending.remove(int(payload))
        result.append((kind, payload, raw))
    return result


def compact_disk(source, destination, keep_notes):
    if not 0 <= keep_notes <= STATE_SECTORS:
        raise ValueError(f"Keep between 0 and {STATE_SECTORS} recent notes")
    original = source.read_bytes()
    existing = parse_records(original)
    completed = {int(payload) for kind, payload, _ in existing if kind == DONE}
    notes = [index for index, (kind, _, _) in enumerate(existing, 1) if kind == NOTE]
    selected = set(notes[len(notes) - keep_notes:]) if keep_notes else set()
    latest = {}
    for index, (kind, _, _) in enumerate(existing, 1):
        if kind in (SESSION, CHECKLIST_VERSION):
            latest[kind] = index
        elif kind == TASK and index not in completed:
            selected.add(index)
    selected.update(latest.values())
    if len(selected) >= STATE_SECTORS:
        raise ValueError("The snapshot would leave no free journal slots")
    if source.read_bytes() != original:
        raise ValueError("The source changed during compaction. Stop the VM before retrying")
    task_ids = {}
    records = []
    for previous_id in sorted(selected):
        kind, _, raw = existing[previous_id - 1]
        records.append(raw)
        if kind == TASK:
            task_ids[str(previous_id)] = len(records)
    write_disk(destination, records)
    return {
        "source_sha256": hashlib.sha256(original).hexdigest(),
        "source_records": len(existing),
        "snapshot_records": len(records),
        "active_task_ids": task_ids,
        "history_preserved_in_source": True,
    }


def import_checklist(source, instructions, destination):
    existing = load_records(source)
    content = instructions.read_bytes()
    revision = hashlib.sha256(content).hexdigest().encode()
    if any(payload == revision for kind, payload, _ in existing if kind == CHECKLIST_VERSION):
        raise ValueError("This checklist version is already recorded")
    records = [entry[2] for entry in existing]
    additions = checklist_records(content.decode("utf-8"), instructions, start=len(records) + 1)
    if not additions:
        raise ValueError("The new checklist has no task items")
    records.append(record(len(records) + 1, CHECKLIST_VERSION, revision))
    write_disk(destination, [*records, *additions])
    return revision.decode()
