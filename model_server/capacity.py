"""Memory planning for known single-slot CPU context caches."""

if __package__:
    from .common import GIB
else:
    from common import GIB


FULL_ATTENTION_MODELS = frozenset({"qwen3", "qwen3moe"})
GGUF_LAYOUT_KEYS = {
    "layers": "block_count",
    "heads": "attention.head_count_kv",
    "key_length": "attention.key_length",
    "value_length": "attention.value_length",
}
CACHE_STORAGE = {"f16": (1, 2), "q8_0": (32, 34)}
GENERIC_CONTEXT_BYTES = 512 * 1024
MIN_CONTEXT = 1024
MAX_CONTEXT = 32768
CONTEXT_STEP = 1024


def layout_shape(layout):
    arch = layout.get("architecture") if isinstance(layout, dict) else None
    if not isinstance(arch, str) or arch not in FULL_ATTENTION_MODELS:
        return None
    layers, heads, key_length, value_length = (layout.get(key) for key in GGUF_LAYOUT_KEYS)
    dimensions = (layers, heads, key_length, value_length)
    if any(type(item) is not int for item in dimensions):
        return None
    if not (1 <= layers <= 128 and 1 <= heads <= 128 and
            32 <= key_length <= 512 and 32 <= value_length <= 512):
        return None
    return dimensions


def gguf_layout(architecture, properties):
    if architecture not in FULL_ATTENTION_MODELS:
        return None
    candidate = {"architecture": architecture, **{
        name: properties.get(f"{architecture}.{suffix}") for name, suffix in GGUF_LAYOUT_KEYS.items()}}
    return candidate if layout_shape(candidate) else None


def kv_cache_size(layout, context, cache_type):
    shape = layout_shape(layout)
    if shape is None or not isinstance(cache_type, str) or cache_type not in CACHE_STORAGE:
        return None
    layers, heads, key_length, value_length = shape
    block_elements, block_bytes = CACHE_STORAGE[cache_type]
    if key_length % block_elements or value_length % block_elements:
        return None
    # llama.cpp b13171 rounds each slot to 256 tokens. One slot is configured.
    cells = (context + 255) // 256 * 256
    bytes_per_token = layers * heads * ((key_length + value_length) // block_elements) * block_bytes
    return cells * bytes_per_token


def memory_profile(weight_bytes, context, layout=None, cache_type="f16"):
    cache = kv_cache_size(layout, context, cache_type)
    # The file size bounds mapped weights. Keep workspace headroom for graph
    # and backend buffers. The engine's cgroup remains the runtime limit.
    workspace = 3 * GIB
    if cache is not None:
        workspace += (weight_bytes + 19) // 20
    context_bytes = cache if cache is not None else context * GENERIC_CONTEXT_BYTES
    return {"estimated": weight_bytes + workspace + context_bytes, "kv_bytes": cache,
            "workspace_bytes": workspace, "weights_bytes": weight_bytes, "cache_type": cache_type}


def memory_estimate(weight_bytes, context, layout=None, cache_type="f16"):
    return memory_profile(weight_bytes, context, layout, cache_type)["estimated"]


def lower_context_in_budget(weight_bytes, context, budget, layout=None, cache_type="f16"):
    """Find the largest smaller context selectable in the dashboard."""
    first_candidate = (context - 1) // CONTEXT_STEP * CONTEXT_STEP
    for candidate in range(first_candidate, MIN_CONTEXT - 1, -CONTEXT_STEP):
        if memory_estimate(weight_bytes, candidate, layout, cache_type) <= budget:
            return candidate
    return None
