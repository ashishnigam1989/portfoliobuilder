"use client";

import { useEffect, useState } from "react";

import { useAdminStaff } from "@/components/admin-shell";
import { problemCode, problemMessage, studioClient } from "@/lib/browser-api";

type CaseRow = {
  id: string;
  case_number: number;
  status: string;
  reason_category: string;
  target_portfolio_id: string | null;
  version: number;
};

export default function ModerationPage() {
  const staff = useAdminStaff();
  const [rows, setRows] = useState<CaseRow[]>([]);
  const [selected, setSelected] = useState<CaseRow | null>(null);
  const [justification, setJustification] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!staff.ready) {
      return;
    }
    void load();
    // staff.generation reloads after justification or step-up.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [staff.ready, staff.generation]);

  async function load() {
    const result = await studioClient().GET("/api/v1/admin/moderation-cases", {
      headers: staff.headers(),
      params: { query: { status: "OPEN" } },
    });
    if (result.response.status === 403 && problemCode(result.error) === "AUTH_STEP_UP_REQUIRED") {
      staff.requireStepUp();
      return;
    }
    if (!result.response.ok || !isCasePage(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    setError(null);
    setRows(result.data.items);
  }

  async function suspend(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) {
      return;
    }
    const result = await studioClient().POST("/api/v1/admin/moderation-cases/{case_id}/actions", {
      headers: staff.headers(selected.version),
      params: { path: { case_id: selected.id } },
      body: {
        version: selected.version,
        action: "SUSPEND_PORTFOLIO",
        resolution_justification: justification,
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
    setMessage("The public URL is suspended. The next visit no longer resolves.");
    setSelected(null);
    setJustification("");
    await load();
  }

  return (
    <main id="main" className="studio-wide">
      <h1>Moderation</h1>
      <p>Manual review only. Suspending a case takes the public URL offline.</p>
      {!staff.ready ? <p>Add a ticket and reason above before the queue loads.</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {message ? <p role="status">{message}</p> : null}
      <ul>
        {rows.map((row) => (
          <li key={row.id}>
            <button type="button" onClick={() => setSelected(row)}>
              Case {row.case_number}: {row.reason_category} ({row.status})
            </button>
          </li>
        ))}
      </ul>
      {rows.length === 0 && staff.ready ? <p>No open cases.</p> : null}
      {selected ? (
        <form onSubmit={suspend}>
          <h2>Suspend case {selected.case_number}</h2>
          <label>
            Resolution
            <textarea
              name="justification"
              minLength={10}
              value={justification}
              onChange={(event) => setJustification(event.target.value)}
              required
            />
          </label>
          <button type="submit">Suspend public URL</button>
        </form>
      ) : null}
    </main>
  );
}

function isCasePage(value: unknown): value is { items: CaseRow[] } {
  if (!value || typeof value !== "object" || !("items" in value)) {
    return false;
  }
  const items = value.items;
  return Array.isArray(items);
}
