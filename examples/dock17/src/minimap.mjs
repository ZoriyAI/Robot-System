import { sampleTrack, TRACK_LENGTH } from "./simulation.mjs";

export const MAP_WIDTH = 172;
export const MAP_HEIGHT = 110;

const route = Array.from({ length: 122 }, (_, index) => sampleTrack(index / 121 * TRACK_LENGTH));
const xs = route.map(point => point.x);
const zs = route.map(point => point.z);
const left = Math.min(...xs);
const top = Math.min(...zs);
const scale = Math.min((MAP_WIDTH - 19) / (Math.max(...xs) - left),
    (MAP_HEIGHT - 20) / (Math.max(...zs) - top));

export function plotTrackPoint(point) {
    return [10 + (point.x - left) * scale, 12 + (point.z - top) * scale];
}

export const outline = route.map(plotTrackPoint);
