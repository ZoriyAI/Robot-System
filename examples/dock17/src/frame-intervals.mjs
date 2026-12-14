export function createFrameIntervals(capacity = 600) {
    const ring = new Float64Array(capacity);
    let count = 0;
    let cursor = 0;

    return {
        reset() { count = 0; cursor = 0; },
        push(milliseconds) {
            if (!Number.isFinite(milliseconds) || milliseconds <= 0) return;
            ring[cursor] = milliseconds;
            cursor = (cursor + 1) % ring.length;
            count = Math.min(count + 1, ring.length);
        },
        snapshot() {
            if (!count) return { samples: 0, p50Ms: null, p95Ms: null, maxMs: null, over33ms: 0 };
            const sorted = ring.slice(0, count).sort();
            const percentile = ratio => sorted[Math.ceil(count * ratio) - 1];
            return { samples: count, p50Ms: percentile(.5), p95Ms: percentile(.95),
                maxMs: sorted[count - 1], over33ms: sorted.filter(milliseconds => milliseconds > 1000 / 30).length };
        },
    };
}
