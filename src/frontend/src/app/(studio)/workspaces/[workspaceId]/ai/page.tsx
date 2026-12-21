"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { SuggestionReview } from "@/components/suggestion-review";
import { type SuggestionView, isSuggestion } from "@/lib/ai-review";
import { problemMessage, studioClient } from "@/lib/browser-api";

type Row = {
  id: string;
  capability_key: string;
  target_field_key: string;
  status: string;
  created_at?: string | null;
  expires_at?: string | null;
};

export default function SuggestionsPage() {
  const params = useParams<{ workspaceId: string }>();
  const workspaceId = params.workspaceId ?? "";
  const [rows, setRows] = useState<Row[]>([]);
  const [history, setHistory] = useState(false);
  const [usage, setUsage] = useState<string>("Usage is loading.");
  const [ledger, setLedger] = useState<string[]>([]);
  const [suggestion, setSuggestion] = useState<SuggestionView | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!workspaceId) {
      return;
    }
    void load();
    // load closes over history and workspaceId, which are the effect inputs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspaceId, history]);

  async function load() {
    const listed = await studioClient().GET("/api/v1/workspaces/{workspace_id}/ai/suggestions", {
      params: {
        path: { workspace_id: workspaceId },
        query: { status: history ? undefined : "PENDING_REVIEW" },
      },
    });
    if (listed.response.ok && isRows(listed.data)) {
      setRows(listed.data.items.filter((item) => (history ? item.status !== "PENDING_REVIEW" : true)));
    }
    const summary = await studioClient().GET("/api/v1/workspaces/{workspace_id}/ai/usage", {
      params: { path: { workspace_id: workspaceId } },
    });
    if (summary.response.ok && isUsage(summary.data)) {
      const cap =
        summary.data.request_cap == null
          ? "No numeric request cap is set."
          : `${summary.data.requests_used} of ${summary.data.request_cap} requests used.`;
      setUsage(`${summary.data.requests_used} requests and ${summary.data.tokens_used} tokens this month. ${cap}`);
    }
    const entries = await studioClient().GET("/api/v1/workspaces/{workspace_id}/ai/usage/ledger", {
      params: { path: { workspace_id: workspaceId } },
    });
    if (entries.response.ok && isLedger(entries.data)) {
      setLedger(
        entries.data.items.map(
          (item) => `${item.capability_key} ${item.outcome_status} ${item.created_at ?? ""}`,
        ),
      );
    }
  }

  async function openRow(id: string) {
    const result = await studioClient().GET(
      "/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}",
      { params: { path: { workspace_id: workspaceId, suggestion_id: id } } },
    );
    if (result.response.ok && isSuggestion(result.data)) {
      if (result.data.status !== "PENDING_REVIEW") {
        setMessage("History does not offer Approve again.");
        setSuggestion(null);
        return;
      }
      setSuggestion(result.data);
      return;
    }
    setError(problemMessage(result.error));
  }

  return (
    <main id="main">
      <h1>Suggestions</h1>
      <p>
        <Link href={`/workspaces/${workspaceId}/profile`}>Back to profile</Link>
      </p>
      <button type="button" onClick={() => setHistory((current) => !current)}>
        {history ? "Show waiting suggestions" : "History"}
      </button>
      <ul>
        {rows.length === 0 ? <li>No suggestions in this view.</li> : null}
        {rows.map((row) => (
          <li key={row.id}>
            <button type="button" onClick={() => void openRow(row.id)}>
              {row.capability_key} for {row.target_field_key}
            </button>
            <span>
              {" "}
              {row.created_at ?? ""} {row.expires_at ? `expires ${row.expires_at}` : ""}
            </span>
          </li>
        ))}
      </ul>
      <h2>AI usage</h2>
      <p>{usage}</p>
      <ul>
        {ledger.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {message ? <p role="status">{message}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {suggestion ? (
        <SuggestionReview
          workspaceId={workspaceId}
          suggestion={suggestion}
          onClose={() => setSuggestion(null)}
          onDecided={(status) => {
            setMessage(status);
            void load();
          }}
        />
      ) : null}
    </main>
  );
}

function isRows(value: unknown): value is { items: Row[] } {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}

function isUsage(value: unknown): value is {
  requests_used: number;
  tokens_used: number;
  request_cap: number | null;
} {
  return Boolean(
    value &&
      typeof value === "object" &&
      "requests_used" in value &&
      "tokens_used" in value &&
      typeof value.requests_used === "number",
  );
}

function isLedger(value: unknown): value is {
  items: { capability_key: string; outcome_status: string; created_at?: string | null }[];
} {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}
