"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

type AuditRow = {
  id: string;
  occurred_at: string;
  action_key: string;
  actor_role: string | null;
  target_entity_type: string;
};

export default function WorkspaceAuditPage() {
  const params = useParams<{ workspaceId: string }>();
  const workspaceId = params.workspaceId ?? "";
  const [rows, setRows] = useState<AuditRow[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!workspaceId) {
      return;
    }
    void load(null, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspaceId]);

  async function load(next: string | null, replace: boolean) {
    const result = await studioClient().GET("/api/v1/workspaces/{workspace_id}/audit-logs", {
      params: {
        path: { workspace_id: workspaceId },
        query: { limit: 25, cursor: next ?? undefined },
      },
    });
    const body = result.data;
    if (!result.response.ok || !isAuditPage(body)) {
      setError(problemMessage(result.error));
      return;
    }
    const items = body.items;
    const nextCursor = body.page_info.next_cursor;
    setError(null);
    setRows((current) => (replace ? items : [...current, ...items]));
    setCursor(nextCursor);
  }

  return (
    <main id="main" className="studio-wide">
      <h1>Audit trail</h1>
      <p>Actions in this workspace. Another workspace’s records are not listed here.</p>
      {error ? <p role="alert">{error}</p> : null}
      {rows.length === 0 && !error ? <p>No audit events yet.</p> : null}
      <ul>
        {rows.map((row) => (
          <li key={row.id}>
            {row.occurred_at} {row.action_key} {row.actor_role ?? "member"} {row.target_entity_type}
          </li>
        ))}
      </ul>
      {cursor ? (
        <button type="button" onClick={() => void load(cursor, false)}>
          Load more
        </button>
      ) : null}
    </main>
  );
}

function isAuditPage(value: unknown): value is {
  items: AuditRow[];
  page_info: { next_cursor: string | null };
} {
  return Boolean(value && typeof value === "object" && "items" in value && "page_info" in value);
}
