import { describe, expect, it } from "vitest";

import {
  CATALOG_FALLBACK,
  PREVIEW_FRAME_WIDTHS,
  catalogIsReferenceData,
} from "../../../src/frontend/src/lib/draft-studio";

describe("draft studio copy", () => {
  it("treats the seed catalog as reference data", () => {
    expect(catalogIsReferenceData(CATALOG_FALLBACK)).toBe(true);
    expect(catalogIsReferenceData("The final count is 6 templates")).toBe(false);
  });

  it("offers the three preview widths", () => {
    expect(PREVIEW_FRAME_WIDTHS).toEqual([320, 768, 1280]);
  });
});
