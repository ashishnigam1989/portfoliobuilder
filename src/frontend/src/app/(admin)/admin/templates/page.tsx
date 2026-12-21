"use client";

import { useEffect, useState } from "react";

import { useAdminStaff } from "@/components/admin-shell";
import { problemCode, problemMessage, studioClient } from "@/lib/browser-api";

type TemplateRow = {
  id: string;
  slug: string;
  status: string;
  version: number;
  display_name: string;
};

export default function TemplateAdminPage() {
  const staff = useAdminStaff();
  const [rows, setRows] = useState<TemplateRow[]>([]);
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
    const result = await studioClient().GET("/api/v1/admin/templates", {
      headers: staff.headers(),
    });
    if (result.response.status === 403 && problemCode(result.error) === "AUTH_STEP_UP_REQUIRED") {
      staff.requireStepUp();
      return;
    }
    if (!result.response.ok || !isTemplatePage(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    setError(null);
    setRows(result.data.items);
  }

  async function setStatus(row: TemplateRow, status: "ACTIVE" | "DEPRECATED") {
    const result = await studioClient().PATCH("/api/v1/admin/templates/{template_id}", {
      headers: staff.headers(row.version),
      params: { path: { template_id: row.id } },
      body: { version: row.version, status },
    });
    if (result.response.status === 403 && problemCode(result.error) === "AUTH_STEP_UP_REQUIRED") {
      staff.requireStepUp();
      return;
    }
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage(
      status === "DEPRECATED"
        ? `${row.display_name} is deprecated. Published pages keep the version they already pinned.`
        : `${row.display_name} is active again.`,
    );
    await load();
  }

  return (
    <main id="main" className="studio-wide">
      <h1>Templates</h1>
      <p>Deprecating a template stops new selections. It does not change a published snapshot pin.</p>
      {!staff.ready ? <p>Add a ticket and reason above before the catalog loads.</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {message ? <p role="status">{message}</p> : null}
      <ul>
        {rows.map((row) => (
          <li key={row.id}>
            <span>
              {row.display_name} ({row.slug}) {row.status}
            </span>
            {row.status === "ACTIVE" ? (
              <button type="button" onClick={() => void setStatus(row, "DEPRECATED")}>
                Deprecate {row.slug}
              </button>
            ) : null}
            {row.status === "DEPRECATED" ? (
              <button type="button" onClick={() => void setStatus(row, "ACTIVE")}>
                Restore {row.slug}
              </button>
            ) : null}
          </li>
        ))}
      </ul>
    </main>
  );
}

function isTemplatePage(value: unknown): value is { items: TemplateRow[] } {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}
