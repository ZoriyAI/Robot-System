"""A bounded view of whether new work can enter a Main model route."""

from datetime import datetime, timezone


MAX_AGENT_PERMIT_SECONDS = 3720


def model_capacity(model, ready, free, waiting):
    available = free if not waiting else 0
    return {"model": model, "state": "ready" if available else "busy" if ready else "unavailable",
            "ready_replicas": ready, "available_replicas": available, "request_waiting": waiting,
            "observed_at": datetime.now(timezone.utc).isoformat()}
