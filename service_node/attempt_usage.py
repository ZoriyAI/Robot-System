"""Count measured OpenCode steps without filling gaps with invented tokens."""

MAX_STEPS = 16
MAX_STEP_TOKENS = 10_000_000
TOKEN_FIELDS = ("input_tokens", "output_tokens", "reasoning_tokens", "cache_read_tokens", "cache_write_tokens")
REQUIRED_COUNTS = TOKEN_FIELDS[:2]


def count(value, bound=MAX_STEP_TOKENS):
    return value if type(value) is int and 0 <= value <= bound else None


def step_counts(tokens):
    if not isinstance(tokens, dict):
        return None
    cache = tokens.get("cache")
    cache = cache if isinstance(cache, dict) else {}
    fields = (tokens.get("input"), tokens.get("output"), tokens.get("reasoning"), cache.get("read"), cache.get("write"))
    measured = dict(zip(TOKEN_FIELDS, map(count, fields)))
    return measured if all(measured[field] is not None for field in REQUIRED_COUNTS) else None


def observed_usage(parts):
    """Count each distinct finished step once. Conflicting duplicates invalidate the usage evidence."""
    steps = {}
    for part in parts:
        identity = (part.get("sessionID"), part.get("id"))
        if not all(isinstance(value, str) and 1 <= len(value) <= 160 for value in identity):
            return None
        measured = step_counts(part.get("tokens"))
        if identity in steps and measured != steps[identity]:
            return None
        steps[identity] = measured
    counts = [value for value in steps.values() if value is not None]
    if not counts or len(steps) > MAX_STEPS:
        return None
    return {"source": "opencode_step_finish", "observed_steps": len(steps), "metered_steps": len(counts),
            **{key: sum(row[key] for row in counts) if all(row[key] is not None for row in counts) else None
               for key in TOKEN_FIELDS}}


def validated_usage(value):
    if not isinstance(value, dict) or set(value) != {"source", "observed_steps", "metered_steps", *TOKEN_FIELDS}:
        raise ValueError("teamAttemptUsage")
    observed, covered = value["observed_steps"], value["metered_steps"]
    if (value["source"] != "opencode_step_finish" or type(observed) is not int or type(covered) is not int
            or not 1 <= covered <= observed <= MAX_STEPS):
        raise ValueError("teamAttemptUsage")
    for key in TOKEN_FIELDS:
        item = value[key]
        if item is None and key not in REQUIRED_COUNTS:
            continue
        if count(item, bound=covered * MAX_STEP_TOKENS) is None:
            raise ValueError("teamAttemptUsage")
    return value
