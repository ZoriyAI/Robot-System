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
        self.input_tokens = self.output_tokens = self.estimated_decode_rate = None

    def parse_json(self, payload, elapsed_ms):
        try:
            event = json.loads(payload)
        except (ValueError, UnicodeError, RecursionError):
            return
        if not isinstance(event, dict):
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
        if self.stream and self.first_text_ms is None and isinstance(choices, list):
            for choice in choices:
                delta = choice.get("delta") if isinstance(choice, dict) else None
                content = delta.get("content") if isinstance(delta, dict) else None
                if isinstance(content, str) and content.strip():
                    self.first_text_ms = elapsed_ms
                    break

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
        return {"recorded_at": datetime.now(timezone.utc).isoformat(),
                "model": active["id"] if active else None, "context": active["context"] if active else None,
                "stream": self.stream, "status": status, "outcome": outcome,
                "wall_ms": round(elapsed_ms, 1), "queue_ms": round(queue_ms, 1),
                "first_text_ms": self.first_text_ms, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens, "decode_tokens_per_second": self.estimated_decode_rate}
