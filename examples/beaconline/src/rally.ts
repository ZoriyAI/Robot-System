import type { Point, RallyPoint, Route } from "./types";

export interface RallySegment {
  from: Point;
  to: Point;
  start: number;
  end: number;
  route: number;
}

const routeMargin = 36;
export const rallyTapRadius = 42;

const interpolate = (a: Point, b: Point, t: number): Point => [
  a[0] + (b[0] - a[0]) * t,
  a[1] + (b[1] - a[1]) * t,
];

export function rallySegments(routes: Route[], center: Point, radius: number): RallySegment[] {
  const valid: RallySegment[] = [];
  routes.forEach((route, routeIndex) => {
    let offset = 0;
    route.spans.forEach((span, index) => {
      const start = offset;
      offset += span;
      if (span === 0) return;

      const a = route.points[index];
      const b = route.points[index + 1];
      const dx = b[0] - a[0];
      const dy = b[1] - a[1];
      const ax = center[0] - a[0];
      const ay = center[1] - a[1];
      const perpendicular = (ax * dy - ay * dx) / span;
      if (Math.abs(perpendicular) > radius) return;

      const projection = (ax * dx + ay * dy) / (span * span);
      const spread = Math.sqrt(radius * radius - perpendicular * perpendicular) / span;
      const low = Math.max(0, projection - spread, (routeMargin - start) / span);
      const high = Math.min(1, projection + spread, (route.total - routeMargin - start) / span);
      if (low >= high) return;

      valid.push({
        from: interpolate(a, b, low),
        to: interpolate(a, b, high),
        start: start + low * span,
        end: start + high * span,
        route: routeIndex,
      });
    });
  });
  return valid;
}

export function closestRally(segments: RallySegment[], point: Point, radius: number): RallyPoint | undefined {
  let best: RallyPoint | undefined;
  let limit = radius;
  for (const segment of segments) {
    const {from, to, start, end, route} = segment;
    const distance = end - start;
    const projection = ((point[0] - from[0]) * (to[0] - from[0]) +
      (point[1] - from[1]) * (to[1] - from[1])) / (distance * distance);
    const fraction = Math.max(0, Math.min(1, projection));
    const at = interpolate(from, to, fraction);
    const separation = Math.hypot(at[0] - point[0], at[1] - point[1]);
    if (separation <= limit && (best === undefined || separation < limit)) {
      limit = separation;
      best = {route, distance: start + distance * fraction};
    }
  }
  return best;
}
