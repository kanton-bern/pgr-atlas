// One map view for every map. Each view is its own iframe, remounted on every
// view switch, so the view lives on window.top, like the chrome state
// (map-controls.ts): switching topics keeps the extent, a page reload starts
// over. Every map opens at the shared view if there is one, and writes it
// when it stops moving.

import type { Map as MapLibreMap, MapLibreEvent } from "maplibre-gl";

import type { MapView } from "@/shared/types";

declare global {
  interface Window {
    __probeMapView?: MapView;
  }
}

function topWindow(): Window {
  return window.top ?? window;
}

/** The view the last map left, or null before the first map of this page load. */
export function sharedView(): MapView | null {
  return topWindow().__probeMapView ?? null;
}

export function currentView(map: MapLibreMap): MapView {
  const { lat, lng } = map.getCenter();
  return { lat, lon: lng, zoom: map.getZoom() };
}

/** Marks a programmatic move (search, "Zoom Kanton Bern") as the user's own. */
export const USER_MOVE = { userMove: true } as const;

type MoveEnd = MapLibreEvent<MouseEvent | TouchEvent | WheelEvent | undefined> & {
  userMove?: boolean;
};

/**
 * Writes the map's view to the shared view whenever it stops moving. With
 * `userMovesOnly`, only a move the user made counts (a drag, a zoom, a search
 * flown with USER_MOVE): the Anriss map opens framed on its Anriss, and that
 * framing alone shouldn't move the other maps.
 */
export function shareView(map: MapLibreMap, { userMovesOnly = false } = {}): void {
  map.on("moveend", (e: MoveEnd) => {
    if (userMovesOnly && !e.originalEvent && !e.userMove) return;
    topWindow().__probeMapView = currentView(map);
  });
}
