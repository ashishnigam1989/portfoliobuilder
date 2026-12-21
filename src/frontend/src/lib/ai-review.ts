/** Pure helpers for the suggestion review screen. */

export const MIN_SOURCE_CHARS = 15;

export const STATUS_READY = "Suggestion ready for review";
export const STATUS_APPROVED = "Suggestion approved";
export const STATUS_EDITED = "Your edited version was saved";
export const STATUS_REJECTED = "Suggestion rejected. Your text is unchanged.";
export const STATUS_BLOCKED = "Suggestion blocked";

export const TONE_PRESETS = [
  "PROFESSIONAL",
  "CONCISE",
  "ENTRY_LEVEL",
  "EXECUTIVE",
  "ACTION_ORIENTED",
] as const;

export type TonePreset = (typeof TONE_PRESETS)[number];

export type DiffPart = {
  kind: "same" | "added" | "removed";
  text: string;
};

export type SuggestionHighlight = {
  highlight_id: string;
  suggested_text: string;
};

export type SuggestionView = {
  id: string;
  status: string;
  version: number;
  capability_key: string;
  target: {
    target_field_key: string;
    target_domain: string;
    captured_target_version: number;
  };
  original_facts: {
    immutable_anchors: Record<string, string>;
    user_supplied_text_or_bullets: string[];
  };
  suggested_payload: {
    value_kind: string;
    text?: string;
    highlights?: SuggestionHighlight[];
  } | null;
  coaching_notes: { tips?: string[] } | null;
  validation_report: {
    passed?: boolean;
    numeric_tokens_in_source?: string[];
  } | null;
  expires_at: string | null;
  provider_metadata: { model_id?: string | null; provider_key?: string | null } | null;
};

export function canImprove(text: string): boolean {
  return text.trim().length >= MIN_SOURCE_CHARS;
}

export function scopeHeading(domain: string): string {
  if (domain === "PORTFOLIO_OVERRIDE") {
    return "This suggestion updates the portfolio override";
  }
  if (domain === "RESUME_OVERRIDE") {
    return "This suggestion updates the resume override";
  }
  return "This suggestion updates the profile";
}

export function confirmCopy(fieldLabel: string): string {
  return `Replace the saved ${fieldLabel} for this profile`;
}

export function currentText(suggestion: SuggestionView): string {
  return suggestion.original_facts.user_supplied_text_or_bullets.join("\n");
}

export function suggestedText(suggestion: SuggestionView): string {
  const payload = suggestion.suggested_payload;
  if (!payload) {
    return "";
  }
  if (payload.value_kind === "HIGHLIGHT_LIST") {
    return (payload.highlights ?? []).map((item) => item.suggested_text).join("\n");
  }
  return payload.text ?? "";
}

export function coachingTips(suggestion: SuggestionView): string[] {
  return suggestion.coaching_notes?.tips ?? [];
}

export function editedPlainPayload(text: string) {
  return { schema_version: 1 as const, value_kind: "PLAIN_TEXT" as const, text };
}

export function editedHighlightPayload(
  highlights: { highlight_id: string; text: string }[],
) {
  return { schema_version: 1 as const, value_kind: "HIGHLIGHT_LIST" as const, highlights };
}

export function plainFromDoc(value: unknown): string {
  const parts: string[] = [];
  const walk = (node: unknown) => {
    if (!node || typeof node !== "object") {
      return;
    }
    if (Array.isArray(node)) {
      node.forEach(walk);
      return;
    }
    const record = node as { text?: unknown; content?: unknown };
    if (typeof record.text === "string") {
      parts.push(record.text);
    }
    walk(record.content);
  };
  walk(value);
  return parts.join(" ").replace(/\s+/g, " ").trim();
}

export function docFromPlain(text: string) {
  return {
    schema_version: 1 as const,
    type: "doc" as const,
    content: [{ type: "paragraph" as const, content: [{ type: "text" as const, text }] }],
  };
}

export function diffWords(before: string, after: string): DiffPart[] {
  const left = before.split(/\s+/).filter(Boolean);
  const right = after.split(/\s+/).filter(Boolean);
  const scores = Array.from({ length: left.length + 1 }, () => Array<number>(right.length + 1).fill(0));
  for (let i = left.length - 1; i >= 0; i -= 1) {
    for (let j = right.length - 1; j >= 0; j -= 1) {
      scores[i][j] =
        left[i] === right[j] ? scores[i + 1][j + 1] + 1 : Math.max(scores[i + 1][j], scores[i][j + 1]);
    }
  }
  const parts: DiffPart[] = [];
  let i = 0;
  let j = 0;
  while (i < left.length && j < right.length) {
    if (left[i] === right[j]) {
      parts.push({ kind: "same", text: left[i] });
      i += 1;
      j += 1;
    } else if (scores[i + 1][j] >= scores[i][j + 1]) {
      parts.push({ kind: "removed", text: left[i] });
      i += 1;
    } else {
      parts.push({ kind: "added", text: right[j] });
      j += 1;
    }
  }
  while (i < left.length) {
    parts.push({ kind: "removed", text: left[i] });
    i += 1;
  }
  while (j < right.length) {
    parts.push({ kind: "added", text: right[j] });
    j += 1;
  }
  return parts;
}

export function isSuggestion(value: unknown): value is SuggestionView {
  if (!value || typeof value !== "object") {
    return false;
  }
  const record = value as Partial<SuggestionView>;
  return (
    typeof record.id === "string" &&
    typeof record.status === "string" &&
    typeof record.version === "number" &&
    !!record.target &&
    typeof record.target.captured_target_version === "number" &&
    !!record.original_facts
  );
}

export function providerLabel(modelId: string | null | undefined): string {
  if (!modelId || modelId.startsWith("fake-")) {
    return "Generated with the in-process review model";
  }
  if (modelId.toLowerCase().includes("claude")) {
    return "Generated with the backup model";
  }
  return "Generated with the primary model";
}
