"use client";

import { useParams } from "next/navigation";
import { useState } from "react";

import { useAdminStaff } from "@/components/admin-shell";
import { problemCode, problemMessage, studioClient } from "@/lib/browser-api";

type Diagnostics = {
  workspace_id: string;
  workspace_status: string;
  workspace_kind: string;
  display_name: string;
  portfolios: { id: string; visibility_mode: string; version: number }[];
  custom_domains: { hostname: string; status: string }[];
  ai_usage: { requests: number; tokens: number };
  audit_event_count: number;
};

export default function SupportDiagnosticsPage() {
  const staff = useAdminStaff();
  const params = useParams<{ workspaceId: string }>();
  const workspaceId = params.workspaceId ?? "";
  const [report, setReport] = useState<Diagnostics | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    const result = await studioClient().GET("/api/v1/support/workspaces/{workspace_id}/diagnostics", {
      headers: staff.headers(),
      params: { path: { workspace_id: workspaceId } },
    });
    if (result.response.status === 403 && problemCode(result.error) === "AUTH_STEP_UP_REQUIRED") {
      staff.requireStepUp();
      return;
    }
    if (!result.response.ok || !isDiagnostics(result.data)) {
      setError(problemMessage(result.error));
      setReport(null);
      return;
    }
    setError(null);
    setReport(result.data);
  }

  return (
    <main id="main" className="studio-wide">
      <h1>Workspace diagnostics</h1>
      <p>Read only. There are no controls that change career content.</p>
      {!staff.ready ? <p>Add a ticket and reason above before diagnostics load.</p> : null}
      <button type="button" onClick={() => void load()} disabled={!staff.ready}>
        Load diagnostics
      </button>
      {error ? <p role="alert">{error}</p> : null}
      {report ? (
        <dl>
          <dt>Workspace</dt>
          <dd>
            {report.display_name} ({report.workspace_status}, {report.workspace_kind})
          </dd>
          <dt>Portfolios</dt>
          <dd>
            {report.portfolios.length === 0
              ? "None"
              : report.portfolios.map((row) => `${row.visibility_mode} v${row.version}`).join(", ")}
          </dd>
          <dt>Custom domains</dt>
          <dd>
            {report.custom_domains.length === 0
              ? "None"
              : report.custom_domains.map((row) => `${row.hostname} ${row.status}`).join(", ")}
          </dd>
          <dt>AI usage</dt>
          <dd>
            {report.ai_usage.requests} requests, {report.ai_usage.tokens} tokens
          </dd>
          <dt>Audit events</dt>
          <dd>{report.audit_event_count}</dd>
        </dl>
      ) : null}
    </main>
  );
}

function isDiagnostics(value: unknown): value is Diagnostics {
  return Boolean(
    value &&
      typeof value === "object" &&
      "workspace_id" in value &&
      "portfolios" in value &&
      "ai_usage" in value,
  );
}
