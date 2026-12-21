"use client";

import { useEffect, useState } from "react";

import { useAdminStaff } from "@/components/admin-shell";
import { problemCode, problemMessage, studioClient } from "@/lib/browser-api";

type HandleRow = {
  handle: string;
  reservation_scope: string;
  is_system_locked: boolean;
  reason: string;
};

export default function ReservedHandlesPage() {
  const staff = useAdminStaff();
  const [rows, setRows] = useState<HandleRow[]>([]);
  const [handle, setHandle] = useState("");
  const [reason, setReason] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!staff.ready) {
      return;
    }
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [staff.ready, staff.generation]);

  async function load() {
    const result = await studioClient().GET("/api/v1/admin/reserved-handles", {
      headers: staff.headers(),
      params: { query: { limit: 100 } },
    });
    if (result.response.status === 403 && problemCode(result.error) === "AUTH_STEP_UP_REQUIRED") {
      staff.requireStepUp();
      return;
    }
    if (!result.response.ok || !isHandlePage(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    setError(null);
    setRows(result.data.items);
  }

  async function createHandle(event: React.FormEvent) {
    event.preventDefault();
    const result = await studioClient().POST("/api/v1/admin/reserved-handles", {
      headers: staff.headers(),
      body: {
        handle,
        reservation_scope: "BOTH",
        category: "BRAND",
        reason,
      },
    });
    if (result.response.status === 403 && problemCode(result.error) === "AUTH_STEP_UP_REQUIRED") {
      staff.requireStepUp();
      return;
    }
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage(`${handle.trim().toLowerCase()} is reserved. A later slug claim will be refused.`);
    setHandle("");
    setReason("");
    await load();
  }

  async function remove(row: HandleRow) {
    const result = await studioClient().DELETE("/api/v1/admin/reserved-handles/{handle}", {
      headers: staff.headers(),
      params: { path: { handle: row.handle } },
    });
    if (result.response.status === 403 && problemCode(result.error) === "AUTH_STEP_UP_REQUIRED") {
      staff.requireStepUp();
      return;
    }
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage(`${row.handle} was removed from the reserved list.`);
    await load();
  }

  return (
    <main id="main" className="studio-wide">
      <h1>Reserved handles</h1>
      <p>System-locked handles stay in place. A new handle blocks a later public slug claim.</p>
      {!staff.ready ? <p>Add a ticket and reason above before the list loads.</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {message ? <p role="status">{message}</p> : null}
      <form onSubmit={createHandle}>
        <label>
          Handle
          <input name="handle" value={handle} onChange={(event) => setHandle(event.target.value)} required />
        </label>
        <label>
          Reason
          <input name="reason" value={reason} onChange={(event) => setReason(event.target.value)} required />
        </label>
        <button type="submit">Reserve handle</button>
      </form>
      <ul>
        {rows.map((row) => (
          <li key={row.handle}>
            <span>
              {row.handle} ({row.reservation_scope})
              {row.is_system_locked ? " locked" : ""}
            </span>
            {row.is_system_locked ? null : (
              <button type="button" onClick={() => void remove(row)}>
                Delete {row.handle}
              </button>
            )}
          </li>
        ))}
      </ul>
    </main>
  );
}

function isHandlePage(value: unknown): value is { items: HandleRow[] } {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}
