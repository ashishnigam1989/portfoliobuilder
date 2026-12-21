"use client";

import { useEffect, useId, useRef, useState } from "react";

import {
  STATUS_APPROVED,
  STATUS_EDITED,
  STATUS_READY,
  STATUS_REJECTED,
  type SuggestionView,
  coachingTips,
  confirmCopy,
  currentText,
  diffWords,
  editedHighlightPayload,
  editedPlainPayload,
  providerLabel,
  scopeHeading,
  suggestedText,
} from "@/lib/ai-review";
import { problemMessage, studioClient } from "@/lib/browser-api";

export function SuggestionReview({
  workspaceId,
  suggestion,
  onClose,
  onDecided,
}: {
  workspaceId: string;
  suggestion: SuggestionView;
  onClose: () => void;
  onDecided: (message: string, nextText: string | null) => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const statusRef = useRef<HTMLParagraphElement>(null);
  const titleId = useId();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(suggestedText(suggestion));
  const [confirming, setConfirming] = useState<"approve" | "edit" | null>(null);
  const [message, setMessage] = useState(STATUS_READY);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const field = suggestion.target.target_field_key.replaceAll("_", " ");
  const saved = currentText(suggestion);
  const modelText = suggestedText(suggestion);
  const tips = coachingTips(suggestion);
  const anchors = Object.entries(suggestion.original_facts.immutable_anchors ?? {});
  const numbers = suggestion.validation_report?.numeric_tokens_in_source ?? [];

  useEffect(() => {
    dialogRef.current?.showModal();
  }, []);

  useEffect(() => {
    if (message === STATUS_APPROVED || message === STATUS_EDITED || message === STATUS_REJECTED) {
      statusRef.current?.focus();
    }
  }, [message]);

  function close() {
    if (editing && draft !== modelText) {
      const discard = window.confirm("Discard your edits to this suggestion?");
      if (!discard) {
        return;
      }
    }
    dialogRef.current?.close();
    onClose();
  }

  async function reject() {
    setBusy(true);
    setError(null);
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/reject",
      {
        params: { path: { workspace_id: workspaceId, suggestion_id: suggestion.id } },
        body: { suggestion_version: suggestion.version, rejection_reason: "PREFER_ORIGINAL_VOICE" },
      },
    );
    setBusy(false);
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage(STATUS_REJECTED);
    onDecided(STATUS_REJECTED, null);
  }

  async function apply(kind: "approve" | "edit") {
    setBusy(true);
    setError(null);
    const key = crypto.randomUUID();
    const version = {
      suggestion_version: suggestion.version,
      target_expected_version: suggestion.target.captured_target_version,
    };
    const result =
      kind === "approve"
        ? await studioClient().POST(
            "/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/approve",
            {
              params: { path: { workspace_id: workspaceId, suggestion_id: suggestion.id } },
              headers: { "Idempotency-Key": key },
              body: version,
            },
          )
        : await studioClient().POST(
            "/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}/edit-and-approve",
            {
              params: { path: { workspace_id: workspaceId, suggestion_id: suggestion.id } },
              headers: { "Idempotency-Key": key },
              body: {
                ...version,
                edited_payload:
                  suggestion.suggested_payload?.value_kind === "HIGHLIGHT_LIST"
                    ? editedHighlightPayload(draftHighlights(suggestion, draft))
                    : editedPlainPayload(draft),
              },
            },
          );
    setBusy(false);
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      setConfirming(null);
      return;
    }
    const nextMessage = kind === "approve" ? STATUS_APPROVED : STATUS_EDITED;
    const nextText = kind === "approve" ? modelText : draft;
    setMessage(nextMessage);
    onDecided(nextMessage, nextText);
  }

  return (
    <dialog ref={dialogRef} className="suggestion-review" aria-labelledby={titleId} onCancel={(event) => {
      event.preventDefault();
      close();
    }}>
      <h2 id={titleId}>Review suggestion for {field}</h2>
      <p>{scopeHeading(suggestion.target.target_domain)}</p>
      <p ref={statusRef} tabIndex={-1} role="status">
        {message}
      </p>
      <div className="suggestion-columns">
        <section>
          <h3>Current saved text</h3>
          <p>{saved}</p>
        </section>
        <section>
          <h3>Suggested text</h3>
          {editing ? (
            <textarea
              aria-label="Suggested text"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              rows={6}
            />
          ) : (
            <p>
              {diffWords(saved, modelText).map((part, index) => (
                <span key={`${part.kind}-${index}`} className={part.kind === "same" ? undefined : `diff-${part.kind}`}>
                  {part.kind === "removed" ? <span className="visually-hidden">Removed: </span> : null}
                  {part.kind === "added" ? <span className="visually-hidden">Added: </span> : null}
                  {part.text}{" "}
                </span>
              ))}
            </p>
          )}
        </section>
      </div>
      {anchors.length > 0 ? (
        <section>
          <h3>Facts that must stay</h3>
          <ul>
            {anchors.map(([key, value]) => (
              <li key={key}>
                {key}: {value}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <section role="note">
        <h3>Coaching notes, not saved</h3>
        {tips.length === 0 ? <p>No coaching notes.</p> : null}
        <ul>
          {tips.map((tip) => (
            <li key={tip}>{tip}</li>
          ))}
        </ul>
      </section>
      <section>
        <h3>Grounding check</h3>
        <p>{suggestion.validation_report?.passed ? "Passed" : "Not passed"}</p>
        {numbers.length > 0 ? <p>Numbers found in your text: {numbers.join(", ")}</p> : null}
      </section>
      <p>{providerLabel(suggestion.provider_metadata?.model_id)}</p>
      {suggestion.expires_at ? <p>Expires {suggestion.expires_at}</p> : null}
      {confirming ? <p>{confirmCopy(field)}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      <div className="suggestion-actions">
        <button type="button" onClick={() => void reject()} disabled={busy}>
          Reject suggestion
        </button>
        <button type="button" onClick={() => setEditing(true)} disabled={busy}>
          Edit suggestion
        </button>
        {confirming ? (
          <button type="button" onClick={() => void apply(confirming)} disabled={busy}>
            {confirming === "edit" ? "Save and approve" : "Approve suggestion"}
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setConfirming(editing ? "edit" : "approve")}
            disabled={busy}
          >
            {editing ? "Save and approve" : "Approve suggestion"}
          </button>
        )}
        <button type="button" onClick={close}>
          Close
        </button>
      </div>
    </dialog>
  );
}

function draftHighlights(suggestion: SuggestionView, draft: string) {
  const lines = draft.split("\n");
  return (suggestion.suggested_payload?.highlights ?? []).map((item, index) => ({
    highlight_id: item.highlight_id,
    text: lines[index] ?? item.suggested_text,
  }));
}
