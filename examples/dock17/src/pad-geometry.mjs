/** Qwen 27B interval-clipping solution, with a reviewed ESM export. */
export function segmentHitsPad(fromS, fromD, toS, toD, startS, endS, dMin, dMax) {
    const ds = toS - fromS;
    const dd = toD - fromD;
    if (ds <= 0) return false;

    const tS0 = (startS - fromS) / ds;
    const tS1 = (endS - fromS) / ds;
    let tEnter = Math.max(tS0, 0);
    let tExit = Math.min(tS1, 1);

    if (dd === 0) {
        if (fromD < dMin || fromD > dMax) return false;
    } else {
        const left = (dMin - fromD) / dd;
        const right = (dMax - fromD) / dd;
        tEnter = Math.max(tEnter, Math.min(left, right));
        tExit = Math.min(tExit, Math.max(left, right));
    }
    return tEnter <= tExit && tEnter < tS1;
}
