"""CPU inference measurements, correctness checks and repacking policy."""

import json
import math
import re
import time
from urllib.error import HTTPError

if __package__:
    from .common import Conflict
else:
    from common import Conflict

QWEN3_4B_SHA256 = "85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9"


class BenchmarkContextError(ValueError):
    def __init__(self, prompt_tokens, context_tokens):
        super().__init__("The model context is too small for this test.")
        self.prompt_tokens = prompt_tokens
        self.context_tokens = context_tokens


def read_context_error(error):
    with error:
        raw = error.read(16_384) if error.code == 400 else b""
    try:
        payload = json.loads(raw)
    except ValueError:
        return None
    detail = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(detail, dict) and detail.get("type") == "exceed_context_size_error":
        prompt, context = detail.get("n_prompt_tokens"), detail.get("n_ctx")
        if type(prompt) is int and type(context) is int and prompt > context > 0:
            return prompt, context
    return None


def read_completion(engine, request, timeout):
    try:
        with engine.engine_json("/v1/chat/completions", request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as error:
        if rejected := read_context_error(error):
            raise BenchmarkContextError(*rejected) from error
        raise


def select_repack(model, threads, memory_allows_repack, preference, cpu_description, *,
                  context=None, prompt_threads=None):
    if not memory_allows_repack or preference == "off":
        return False
    matched_threads = threads == 8 or (threads == prompt_threads == 4 and context == 4096)
    tested = (matched_threads and "i5-13400F" in cpu_description and
              model["files"][0]["sha256"] == QWEN3_4B_SHA256)
    # The exact CPU and GGUF were faster without repacking in these profiles.
    return not tested


def registry_fixture():
    return [{"id": f"probe-{n:03d}", "device": f"camera-{n % 4}", "driver": "virtio", "fallback": "uvc",
             "width": 640 + n % 3 * 160, "epoch": n, "status": "ready"} for n in range(44)]


def timing_fixture(workload):
    if workload == "repeated-json":
        record = {"device": "camera", "mode": "stream", "state": "ready"}
        expected = {"records": [record] * 8}
        prompt = "Copy the complete JSON object below. Keep every record and field. Return only the JSON.\n"
        return prompt + json.dumps(expected, separators=(",", ":")), expected
    if workload == "registry":
        records = registry_fixture()
        prompt = "Return only the exact JSON object for probe-031 from this registry. Copy every field and value.\n"
        return prompt + "\n".join(json.dumps(record, separators=(",", ":")) for record in records), records[31]
    raise ValueError("Choose a measurement workload.")


def timing_result(completion, expected):
    message = completion["choices"][0]["message"].get("content") or ""
    message = re.sub(r"^```(?:json)?\s*|\s*```$", "", message.strip(), flags=re.IGNORECASE)
    try:
        exact = json.loads(message) == expected
    except ValueError:
        exact = False
    timings = completion.get("timings", {})
    metrics = {key: measurement_number(timings.get(key)) for key in
               ("prompt_per_second", "predicted_per_second", "prompt_ms", "predicted_ms")}
    usage = completion.get("usage", {})
    return {**metrics, "exact": exact, "input_tokens": usage.get("prompt_tokens"),
            "output_tokens": usage.get("completion_tokens")}


def measurement_number(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def sum_measurements(records, key):
    values = [measurement_number(record.get(key)) for record in records]
    return sum(values) if all(value is not None for value in values) else None


def matching_call(message, name, expected):
    calls = message.get("tool_calls")
    if not isinstance(calls, list) or len(calls) != 1 or not isinstance(calls[0], dict):
        return None
    call = calls[0]
    function = call.get("function")
    call_id = call.get("id")
    if (call.get("type") != "function" or not isinstance(call_id, str) or not call_id
            or not isinstance(function, dict) or function.get("name") != name):
        return None
    try:
        args = json.loads(function.get("arguments"))
    except (TypeError, ValueError):
        return None
    if args == expected and all(type(args[key]) is type(value) for key, value in expected.items()):
        return call
    return None


def camera_tool_measurement(complete):
    # Tool calls are scored against a synthetic fixture and never dispatched to a robot.
    fixture = {"camera_id": "front-camera", "width": 640, "revision": "mount-83a"}
    target = {**fixture, "width": fixture["width"] + 160}
    read_name, update_name = "get_camera_mode", "set_camera_width"
    tools = [
        {"type": "function", "function": {"name": name, "description": description,
         "parameters": {"type": "object", "properties": {key: {"type": kind} for key, kind in fields.items()},
                        "required": list(fields), "additionalProperties": False}}}
        for name, description, fields in (
            (read_name, "Read the camera width and its current configuration revision.", {"camera_id": "string"}),
            (update_name, "Update the width using the configuration revision from the read.",
             {"camera_id": "string", "width": "integer", "revision": "string"}),
        )
    ]
    messages = [{"role": "user", "content": "Call get_camera_mode using the exact camera_id 'front-camera'. "
                 "After receiving the result, call set_camera_width with the same camera_id, its current width "
                 "plus 160 pixels, and the exact revision from the read."}]
    first = complete(messages, tools=tools)
    call = matching_call(first["choices"][0]["message"], read_name, {"camera_id": fixture["camera_id"]})
    completions = [first]
    checks = {"read": call is not None, "update": None}
    if call:
        messages = [*messages, {"role": "assistant", "content": "", "tool_calls": [call]},
                    {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(fixture)}]
        second = complete(messages, tools=tools)
        update = matching_call(second["choices"][0]["message"], update_name, target)
        checks["update"] = update is not None and update["id"] != call["id"]
        completions.append(second)

    timings = [item.get("timings", {}) for item in completions]
    usage = [item.get("usage", {}) for item in completions]
    result = {"checks": checks, "exact": all(checks.values()),
              "input_tokens": sum_measurements(usage, "prompt_tokens"),
              "output_tokens": sum_measurements(usage, "completion_tokens")}
    for phase in ("prompt", "predicted"):
        duration = sum_measurements(timings, phase + "_ms")
        tokens = sum_measurements(timings, phase + "_n")
        result[phase + "_ms"] = duration
        result[phase + "_per_second"] = tokens * 1000 / duration if tokens is not None and duration else None
    return result


def stream_measurement(engine, request, expected, timeout):
    start = time.monotonic()
    first = None
    parts, timings, usage = [], {}, {}
    ended = False
    with engine.engine_json("/v1/chat/completions", request, timeout=timeout) as reply:
        while line := reply.readline(65537):
            if len(line) > 65536 or time.monotonic() - start > timeout:
                raise TimeoutError("The measurement reached its time limit.")
            if not line.startswith(b"data: "):
                continue
            payload = line[6:].strip()
            if payload == b"[DONE]":
                ended = True
                break
            chunk = json.loads(payload)
            timings.update(chunk.get("timings") or {})
            usage.update(chunk.get("usage") or {})
            for choice in chunk.get("choices") or []:
                suffix = choice.get("delta", {}).get("content")
                if isinstance(suffix, str) and suffix:
                    if first is None:
                        first = time.monotonic()
                    parts.append(suffix)
    elapsed = round(1000 * (time.monotonic() - start), 1)
    if not ended or first is None:
        raise OSError("The engine did not finish the streaming measurement.")
    result = timing_result({"choices": [{"message": {"content": "".join(parts)}}],
                            "timings": timings, "usage": usage}, expected)
    cached = timings.get("cache_n")
    if type(cached) is not int:
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    return {**result, "wall_ms": elapsed, "first_visible_ms": round(1000 * (first - start), 1),
            "cached_prompt_tokens": cached if type(cached) is int and cached >= 0 else None}


def registry_followup_measurement(engine, body, deadline):
    records = registry_fixture()
    system = ("Look up virtual devices in this registry. Return exactly the requested JSON object.\n"
              + "\n".join(json.dumps(item, separators=(",", ":")) for item in records))

    def lookup(index, reuse):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("The measurement reached its time limit.")
        request = {**body, "cache_prompt": reuse, "stream": True, "stream_options": {"include_usage": True},
                   "messages": [{"role": "system", "content": system},
                                {"role": "user", "content": f"Return all the fields of probe-{index:03d}."}]}
        return stream_measurement(engine, request, records[index], remaining)

    cold = lookup(21, False)
    warm = lookup(31, True)
    return {**warm, "exact": cold["exact"] and warm["exact"], "cold_exact": cold["exact"],
            "cold_wall_ms": cold["wall_ms"], "cold_first_visible_ms": cold["first_visible_ms"]}


def measure(engine, workload, is_switching):
    tools_workload = workload == "camera-tools"
    followup_workload = workload == "registry-followup"
    if not (tools_workload or followup_workload):
        prompt, expected = timing_fixture(workload)
    if is_switching() or not engine.request.acquire(blocking=False):
        raise Conflict("Model busy. Retry shortly.")
    try:
        if is_switching() or not (active := engine.current()):
            raise Conflict("Activate a model before measuring it.")
        if workload in ("registry", "registry-followup") and active["context"] < 3072:
            raise ValueError("The registry test needs at least 3072 context tokens.")
        body = {"model": active["id"],
                "temperature": 0, "seed": 42, "max_tokens": 192, "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False}}
        start = time.monotonic()

        def complete(messages, **options):
            timeout = 260 - (time.monotonic() - start)
            if timeout <= 0:
                raise TimeoutError("The measurement reached its time limit.")
            request = {**body, "messages": messages, **options}
            return read_completion(engine, request, timeout)

        if followup_workload:
            result = registry_followup_measurement(engine, body, start + 260)
            return {**result, "workload": workload, "settings": active}
        if tools_workload:
            result = camera_tool_measurement(complete)
        else:
            result = timing_result(complete([{"role": "user", "content": prompt}]), expected)
        return {**result, "workload": workload, "settings": active,
                "wall_ms": round(1000 * (time.monotonic() - start), 1)}
    finally:
        engine.request.release()
