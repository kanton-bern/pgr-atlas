// A short pulse that points at something on the map. The Anriss map runs it
// when it opens with the flow small or off-centre: it frames the whole
// Umhüllende (hidden by default), so a small flow can open as a few pixels at
// the edge. Generous on purpose: a pulse too many costs two seconds, a missed
// Anriss costs the user's trust. "Zum Anriss zoomen", "Zum Pixel zoomen" and
// "Zum Gebiet zoomen" run it every time.

import type { Map as MapLibreMap, PaddingOptions } from "maplibre-gl";
import type { FeatureCollection } from "geojson";

/** A screen rectangle in CSS pixels. */
export interface Rect {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

/** Below this share of the visible map's width and height, the flow counts as small. */
export const SMALL_SHARE = 1 / 3;
/** The flow's centre must lie in the middle this share of the visible map, else it is off-centre. */
export const CENTRE_SHARE = 0.5;
/** How long the rings run, in milliseconds (also in pulse.css). */
export const PULSE_MS = 2400;

/** The [west, south, east, north] of every cell, or null without cells. */
export function cellsLonLatBounds(
  cells: FeatureCollection | null,
): [number, number, number, number] | null {
  const corners = (cells?.features ?? []).flatMap((feature) =>
    feature.geometry.type === "Polygon" ? (feature.geometry.coordinates[0] ?? []) : [],
  );
  if (corners.length === 0) return null;
  const lons = corners.map((corner) => corner[0] ?? NaN);
  const lats = corners.map((corner) => corner[1] ?? NaN);
  return [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)];
}

const width = (rect: Rect) => rect.right - rect.left;
const height = (rect: Rect) => rect.bottom - rect.top;

function isSmall(flow: Rect, visible: Rect): boolean {
  return width(flow) < SMALL_SHARE * width(visible) && height(flow) < SMALL_SHARE * height(visible);
}

function isOffCentre(flow: Rect, visible: Rect): boolean {
  const margin = (1 - CENTRE_SHARE) / 2;
  const centreX = (flow.left + flow.right) / 2;
  const centreY = (flow.top + flow.bottom) / 2;
  const insideX =
    Math.abs(centreX - (visible.left + visible.right) / 2) <= (0.5 - margin) * width(visible);
  const insideY =
    Math.abs(centreY - (visible.top + visible.bottom) / 2) <= (0.5 - margin) * height(visible);
  return !(insideX && insideY);
}

function isCut(flow: Rect, visible: Rect): boolean {
  return (
    flow.left < visible.left ||
    flow.right > visible.right ||
    flow.top < visible.top ||
    flow.bottom > visible.bottom
  );
}

/** Whether the flow on screen is small, off the middle, or cut by the visible map's edge. */
export function needsPulse(flow: Rect, visible: Rect): boolean {
  return isSmall(flow, visible) || isOffCentre(flow, visible) || isCut(flow, visible);
}

/** Runs the pulse around the flow if it is small or off-centre; returns whether it did. */
export function pulseIfHardToSee(
  map: MapLibreMap,
  cells: FeatureCollection | null,
  padding: PaddingOptions,
): boolean {
  const bounds = cellsLonLatBounds(cells);
  if (!bounds) return false;
  const [west, south, east, north] = bounds;
  const southWest = map.project([west, south]);
  const northEast = map.project([east, north]);
  const flow = { left: southWest.x, right: northEast.x, top: northEast.y, bottom: southWest.y };
  const container = map.getContainer();
  const visible = {
    left: padding.left ?? 0,
    top: padding.top ?? 0,
    right: container.clientWidth - (padding.right ?? 0),
    bottom: container.clientHeight - (padding.bottom ?? 0),
  };
  if (!needsPulse(flow, visible)) return false;

  pulseAround(map, bounds);
  return true;
}

/** Runs the pulse around [west, south, east, north], whatever its size. */
export function pulseAround(map: MapLibreMap, bounds: [number, number, number, number]): void {
  const [west, south, east, north] = bounds;
  const southWest = map.project([west, south]);
  const northEast = map.project([east, north]);
  const flow = { left: southWest.x, right: northEast.x, top: northEast.y, bottom: southWest.y };
  const container = map.getContainer();
  const centre: [number, number] = [(west + east) / 2, (south + north) / 2];
  const halfDiagonal = Math.hypot(flow.right - flow.left, flow.bottom - flow.top) / 2;
  const pulse = document.createElement("div");
  pulse.className = "anriss-pulse";
  pulse.style.setProperty("--pulse-start", `${String(Math.max(halfDiagonal, 10) + 8)}px`);
  for (let ring = 0; ring < 3; ring++) pulse.appendChild(document.createElement("span"));
  container.appendChild(pulse);
  // Follows the map if the user moves it while the rings run.
  const place = () => {
    const point = map.project(centre);
    pulse.style.transform = `translate(${String(point.x)}px, ${String(point.y)}px)`;
  };
  place();
  map.on("move", place);
  window.setTimeout(() => {
    map.off("move", place);
    pulse.remove();
  }, PULSE_MS);
}
