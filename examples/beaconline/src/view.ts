import { SIZE } from "./content";
import type { Point } from "./types";

export function fieldSize(portrait: boolean) {
  return portrait ? {width: SIZE.height, height: SIZE.width} : SIZE;
}

export function toField(point: Point, portrait: boolean): Point {
  return portrait ? [SIZE.height - point[1], point[0]] : point;
}

export function toWorld(point: Point, portrait: boolean): Point {
  return portrait ? [point[1], SIZE.height - point[0]] : point;
}

export function worldDirection(direction: Point, portrait: boolean): Point {
  return portrait ? [direction[1], -direction[0]] : direction;
}
