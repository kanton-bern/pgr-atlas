import { describe, expect, it } from "vitest";

import { cellsLonLatBounds, needsPulse } from "@/anriss_map/pulse";

const VISIBLE = { left: 0, top: 0, right: 900, bottom: 600 };

describe("needsPulse", () => {
  it("skips a large flow in the middle", () => {
    expect(needsPulse({ left: 250, top: 150, right: 650, bottom: 450 }, VISIBLE)).toBe(false);
  });
  it("pulses a small flow, even in the middle", () => {
    expect(needsPulse({ left: 430, top: 280, right: 470, bottom: 320 }, VISIBLE)).toBe(true);
  });
  it("pulses a large flow whose centre is off the middle", () => {
    expect(needsPulse({ left: 500, top: 100, right: 890, bottom: 500 }, VISIBLE)).toBe(true);
  });
  it("pulses a flow the visible map cuts", () => {
    expect(needsPulse({ left: -20, top: 100, right: 500, bottom: 500 }, VISIBLE)).toBe(true);
  });
});

describe("cellsLonLatBounds", () => {
  it("spans every cell", () => {
    const square = (lon: number, lat: number) => ({
      type: "Feature" as const,
      properties: {},
      geometry: {
        type: "Polygon" as const,
        coordinates: [
          [
            [lon, lat],
            [lon + 1, lat],
            [lon + 1, lat + 1],
            [lon, lat + 1],
            [lon, lat],
          ],
        ],
      },
    });
    expect(
      cellsLonLatBounds({ type: "FeatureCollection", features: [square(7, 46), square(8, 47)] }),
    ).toEqual([7, 46, 9, 48]);
  });
  it("is null without cells", () => {
    expect(cellsLonLatBounds(null)).toBeNull();
    expect(cellsLonLatBounds({ type: "FeatureCollection", features: [] })).toBeNull();
  });
});
