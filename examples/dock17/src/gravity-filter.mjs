// Native device axes from the Device Orientation and Motion specification.
// A stationary screen-up phone reports positive acceleration Z and downward gravity.
const MIN_GRAVITY = 6.8;
const MAX_GRAVITY = 12.8;
const MAX_STEP_SECONDS = .18;
const RAD_PER_DEGREE = Math.PI / 180;

function normalized(x, y, z) {
    const length = Math.hypot(x, y, z);
    return length > 0 ? { x:x/length, y:y/length, z:z/length } : null;
}

function downVector(acceleration) {
    const { x, y, z } = acceleration ?? {};
    if (![x, y, z].every(Number.isFinite)) return null;
    const length = Math.hypot(x, y, z);
    if (length < MIN_GRAVITY || length > MAX_GRAVITY) return null;
    return { x:-x/length, y:-y/length, z:-z/length };
}

function angularRate(rotation) {
    const { alpha, beta, gamma } = rotation ?? {};
    if (![alpha, beta, gamma].every(Number.isFinite)) return null;
    const speed = Math.hypot(beta, gamma, alpha);
    if (speed > 1200) return null;
    return { axis:normalized(beta, gamma, alpha), speed:speed * RAD_PER_DEGREE };
}

// The device rotates with +omega, so a stationary world vector in the device
// basis rotates by -omega. Rodrigues also handles pitch and roll together.
function predictGravity(previous, rate, seconds) {
    if (!rate.axis) return previous;
    const { x, y, z } = rate.axis;
    const radians = rate.speed * seconds;
    const cosine = Math.cos(radians);
    const sine = -Math.sin(radians);
    const along = (x*previous.x + y*previous.y + z*previous.z) * (1 - cosine);
    return {
        x:previous.x*cosine + (y*previous.z - z*previous.y)*sine + x*along,
        y:previous.y*cosine + (z*previous.x - x*previous.z)*sine + y*along,
        z:previous.z*cosine + (x*previous.y - y*previous.x)*sine + z*along,
    };
}

export function createGravityFilter() {
    let estimate = null;
    let lastTime = null;
    return {
        reset() {
            estimate = null;
            lastTime = null;
        },
        read(acceleration, rotation, timeMs) {
            const measured = downVector(acceleration);
            if (!measured || !Number.isFinite(timeMs)) return null;
            const seconds = lastTime === null ? Infinity : (timeMs - lastTime) / 1000;
            if (seconds <= 0) return estimate;
            lastTime = timeMs;
            if (seconds > MAX_STEP_SECONDS) {
                estimate = measured;
                return estimate;
            }
            const rate = angularRate(rotation);
            const predicted = rate ? predictGravity(estimate, rate, seconds) : estimate;
            // Time constants keep the response comparable across event rates.
            const weight = -Math.expm1(-seconds / (rate ? .22 : .09));
            const blend = component => predicted[component] + (measured[component] - predicted[component]) * weight;
            estimate = normalized(blend("x"), blend("y"), blend("z")) ?? measured;
            return estimate;
        },
    };
}
