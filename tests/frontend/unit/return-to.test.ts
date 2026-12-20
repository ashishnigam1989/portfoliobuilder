import { describe, expect, it } from "vitest";

import { safeReturnPath } from "../../../src/frontend/src/lib/return-to";

describe("safeReturnPath", () => {
  it("keeps same-origin studio paths", () => {
    expect(safeReturnPath("/workspaces")).toBe("/workspaces");
    expect(safeReturnPath("/workspaces/abc/settings")).toBe("/workspaces/abc/settings");
    expect(safeReturnPath("/account")).toBe("/account");
  });

  it("drops off-site and unknown returns", () => {
    expect(safeReturnPath("https://evil.example/workspaces")).toBeNull();
    expect(safeReturnPath("//evil.example")).toBeNull();
    expect(safeReturnPath("/login")).toBeNull();
    expect(safeReturnPath("")).toBeNull();
  });
});
