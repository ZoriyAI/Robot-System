"""Read and append Robot X journal records without modifying the source disk."""

import hashlib
import re
import struct

RECORD_BYTES = 512
STATE_SECTORS = 1024
STATE_BYTES = STATE_SECTORS * RECORD_BYTES
LEGACY_STATE_BYTES = 128 * RECORD_BYTES
VALID_STATE_SIZES = (LEGACY_STATE_BYTES, STATE_BYTES)
TASK, DONE, NOTE, SESSION, CHECKLIST_VERSION = range(1, 6)
MAGIC = b"RBTLOG01"
HEADER = struct.Struct("<8sIIHBB")


def checksum(data):
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return value


def record(sequence, kind, payload):
    if not 1 <= len(payload) <= 119 or any(byte < 32 or byte == 127 for byte in payload):
        raise ValueError("Journal labels require 1–119 UTF-8 bytes without control characters")
    data = bytearray(HEADER.pack(MAGIC, sequence, 0, len(payload), kind, 0))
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
        stream.writelines(records)
        stream.truncate(STATE_BYTES)


def load_records(source):
    data = source.read_bytes()
    if len(data) not in VALID_STATE_SIZES:
        raise ValueError("Unsupported source disk size")
    result = []
    pending = set()
    empty = bytes(RECORD_BYTES)
    for offset in range(0, len(data), RECORD_BYTES):
        raw = data[offset:offset + RECORD_BYTES]
        if raw == empty:
            if data[offset:] != bytes(len(data) - offset):
                raise ValueError("Journal has records after a blank sector")
            break
        version, sequence, _, length, kind, reserved = HEADER.unpack_from(raw)
        payload = raw[HEADER.size:HEADER.size + length]
        if (version != MAGIC or sequence != len(result) + 1 or kind not in range(TASK, CHECKLIST_VERSION + 1)
                or reserved or not 1 <= length <= 119 or raw[HEADER.size + length] != 0
                or any(byte < 32 or byte == 127 for byte in payload)
                or struct.unpack_from("<I", raw, 12)[0] != checksum(raw[:12] + b"\0\0\0\0" + raw[16:])):
            raise ValueError(f"Journal record {sequence} failed validation")
        if kind == TASK:
            pending.add(sequence)
        elif kind == DONE:
            if not payload.isdigit() or len(payload) > 4 or int(payload) not in pending:
                raise ValueError(f"Journal record {sequence} completes an invalid task")
            pending.remove(int(payload))
        result.append((kind, payload, raw))
    return result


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
