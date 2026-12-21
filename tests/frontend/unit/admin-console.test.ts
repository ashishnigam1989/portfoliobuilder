import { describe, expect, it } from "vitest";

import { staffHeaders, staffReady } from "../../../src/frontend/src/lib/admin-console";
import { problemCode } from "../../../src/frontend/src/lib/browser-api";

describe("admin console helpers", () => {
  it("builds ticket headers and an optional version", () => {
    expect(staffHeaders(" MOD-1 ", " ABUSE_MODERATION ", 2)).toEqual({
      "X-Admin-Ticket-Id": "MOD-1",
      "X-Admin-Reason-Code": "ABUSE_MODERATION",
      "If-Match": '"v2"',
    });
    expect(staffReady("ab", "ABUSE_MODERATION")).toBe(false);
    expect(staffReady("MOD-1", "ABUSE_MODERATION")).toBe(true);
  });

  it("reads the problem error code", () => {
    expect(problemCode({ error_code: "AUTH_STEP_UP_REQUIRED" })).toBe("AUTH_STEP_UP_REQUIRED");
    expect(problemCode({ detail: "no" })).toBeNull();
  });
});
