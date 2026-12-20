import { describe, expect, it } from "vitest";

import { SECTION_HINTS } from "../../../src/frontend/src/lib/profile-sections";

describe("profile completeness hints", () => {
  it("names empty sections and does not suggest an employer", () => {
    const rendered = Object.values(SECTION_HINTS).join(" ");
    expect(rendered).toContain("Add education");
    expect(rendered).not.toMatch(/Acme|Google|Inc\.|Ltd/);
    expect(Object.values(SECTION_HINTS).every((hint) => hint.length > 0)).toBe(true);
  });
});
