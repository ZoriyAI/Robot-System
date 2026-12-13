export function brakingCue(speed, distance) {
    if (!Number.isFinite(speed) || !Number.isFinite(distance) || speed <= 27 || distance < 0) {
        return false;
    }
    const requiredMetres = (speed * speed - 27 * 27) / (2 * 26) + speed * 0.65;
    return distance <= requiredMetres;
}
