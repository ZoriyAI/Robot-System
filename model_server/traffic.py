"""Retain numeric observations from recent requests without storing their content."""

from collections import deque
from datetime import datetime, timezone
import json
from threading import Lock

if __package__:
    from .bench import measurement_number
    from .history import optional_count
else:
    from bench import measurement_number
    from history import optional_count


CAPACITY = 64
BUFFER_BYTES = 64 * 1024


class Traffic:
    def __init__(self):
        self.records = deque(maxlen=CAPACITY)
        self.lock = Lock()

    def append(self, row):
        with self.lock:
            self.records.appendleft(row)

    def recent(self):
        with self.lock:
            return list(self.records)


class ResponseMetrics:
    def __init__(self, stream):
        self.stream = stream
        self.buffer = bytearray()
        self.dropping = False
        self.first_text_ms = None
        self.complete = False
        self.reply_observed = False
        self.reasoning_observed = False
        self.tool_observed = False
        self.output_limit = False
        self.observation_incomplete = False
        self.input_tokens = self.output_tokens = self.estimated_decode_rate = None

    def parse_json(self, payload, elapsed_ms):
        try:
            event = json.loads(payload)
        except (ValueError, UnicodeError, RecursionError):
            self.observation_incomplete = True
            return
        if not isinstance(event, dict):
            self.observation_incomplete = True
            return
        usage = event.get("usage")
        if isinstance(usage, dict):
            input_tokens = optional_count(usage.get("prompt_tokens"))
            output_tokens = optional_count(usage.get("completion_tokens"))
            if input_tokens is not None:
                self.input_tokens = input_tokens
            if output_tokens is not None:
                self.output_tokens = output_tokens
        timings = event.get("timings")
        if isinstance(timings, dict):
            rate = measurement_number(timings.get("predicted_per_second"))
            if rate is not None:
                self.estimated_decode_rate = rate
        choices = event.get("choices")
        if not isinstance(choices, list):
            return
        for choice in choices:
            if not isinstance(choice, dict):
                self.observation_incomplete = True
                continue
            reason = choice.get("finish_reason")
            self.output_limit |= reason == "length"
            self.tool_observed |= reason in ("tool_calls", "function_call")
            fragment = choice.get("delta" if self.stream else "message")
            if not isinstance(fragment, dict):
                continue
            content = fragment.get("content")
            if isinstance(content, str) and content.strip():
                self.reply_observed = True
                if self.stream and self.first_text_ms is None:
                    self.first_text_ms = elapsed_ms
            elif content is not None and not isinstance(content, str):
                self.observation_incomplete = True
            self.reply_observed |= bool(fragment.get("refusal"))
            self.tool_observed |= bool(fragment.get("tool_calls") or fragment.get("function_call"))
            self.reasoning_observed |= any(isinstance(fragment.get(key), str) and fragment[key].strip()
                                           for key in ("reasoning_content", "reasoning"))

    def feed(self, chunk, elapsed_ms):
        if not self.stream:
            if not self.dropping and len(self.buffer) + len(chunk) <= BUFFER_BYTES:
                self.buffer.extend(chunk)
            else:
                self.buffer.clear()
                self.dropping = True
            return
        *lines, tail = chunk.split(b"\n")
        for fragment in lines:
            if not self.dropping and len(self.buffer) + len(fragment) <= BUFFER_BYTES:
                self.buffer.extend(fragment)
                if self.buffer.startswith(b"data:"):
                    payload = self.buffer[5:].strip()
                    if payload == b"[DONE]":
                        self.complete = True
                    elif self.first_text_ms is None or b'"usage"' in payload or b'"timings"' in payload:
                        self.parse_json(payload, elapsed_ms)
            else:
                self.observation_incomplete = True
            self.buffer.clear()
            self.dropping = False
        if not self.dropping and len(self.buffer) + len(tail) <= BUFFER_BYTES:
            self.buffer.extend(tail)
        else:
            self.buffer.clear()
            self.dropping = True

    def finish(self, active, elapsed_ms, status, outcome, *, queue_ms=0):
        if outcome == "completed":
            if self.stream and not self.complete:
                outcome = "interrupted"
            if not self.stream and not self.dropping:
                self.parse_json(self.buffer, elapsed_ms)
        output_limit_before_reply = (outcome == "completed" and 200 <= status < 300
                                     and self.output_limit and self.reasoning_observed
                                     and not (self.reply_observed or self.tool_observed or self.observation_incomplete))
        return {"recorded_at": datetime.now(timezone.utc).isoformat(),
                "model": active["id"] if active else None, "context": active["context"] if active else None,
                "stream": self.stream, "status": status, "outcome": outcome,
                "output_limit_before_reply": output_limit_before_reply,
                "wall_ms": round(elapsed_ms, 1), "queue_ms": round(queue_ms, 1),
                "first_text_ms": self.first_text_ms, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens, "decode_tokens_per_second": self.estimated_decode_rate}
