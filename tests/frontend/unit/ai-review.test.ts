import { describe, expect, it } from "vitest";

import {
  STATUS_APPROVED,
  STATUS_REJECTED,
  canImprove,
  confirmCopy,
  diffWords,
  editedPlainPayload,
  scopeHeading,
} from "../../../src/frontend/src/lib/ai-review";

describe("ai review helpers", () => {
  it("keeps improve disabled until the field has 15 characters", () => {
    expect(canImprove("Too short")).toBe(false);
    expect(canImprove("Backend engineer building tools")).toBe(true);
  });

  it("labels removed and added words without dropping either side", () => {
    const parts = diffWords("Built webhook workers", "Built reliable webhook workers");
    expect(parts.some((part) => part.kind === "added" && part.text === "reliable")).toBe(true);
    expect(parts.some((part) => part.kind === "same" && part.text === "webhook")).toBe(true);
  });

  it("keeps coaching notes out of the edited payload", () => {
    const payload = editedPlainPayload("Backend engineer building reliable webhook workers");
    expect(payload).toEqual({
      schema_version: 1,
      value_kind: "PLAIN_TEXT",
      text: "Backend engineer building reliable webhook workers",
    });
    expect("coaching_notes" in payload).toBe(false);
  });

  it("names the saved field in the approve confirmation", () => {
    expect(confirmCopy("headline")).toBe("Replace the saved headline for this profile");
    expect(scopeHeading("PORTFOLIO_OVERRIDE")).toContain("portfolio override");
    expect(STATUS_APPROVED).toBe("Suggestion approved");
    expect(STATUS_REJECTED).toBe("Suggestion rejected. Your text is unchanged.");
  });
});
