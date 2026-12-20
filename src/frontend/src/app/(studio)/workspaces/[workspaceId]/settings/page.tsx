"use client";

import { useParams } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

export default function WorkspaceSettingsPage() {
  const params = useParams<{ workspaceId: string }>();
  const [displayName, setDisplayName] = useState("");
  const [version, setVersion] = useState(1);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}", { params: { path: { workspace_id: workspaceId } } })
      .then((result) => {
        if (result.data && isWorkspace(result.data)) {
          setDisplayName(result.data.display_name);
          setVersion(result.data.version);
        }
      });
  }, [params.workspaceId]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    setError(null);
    const result = await studioClient().PATCH("/api/v1/workspaces/{workspace_id}", {
      params: { path: { workspace_id: workspaceId } },
      headers: { "If-Match": `"v${version}"` },
      body: {
        display_name: displayName,
        settings_jsonb: { schema_version: 1 },
        version,
      },
    });
    if (result.response.ok && result.data && isWorkspace(result.data)) {
      setVersion(result.data.version);
      setMessage("Settings saved.");
      return;
    }
    setMessage(null);
    setError(problemMessage(result.error));
  }

  return (
    <main id="main">
      <h1>Workspace settings</h1>
      <form onSubmit={onSubmit}>
        <label htmlFor="display_name">
          Display name
          <input
            id="display_name"
            name="display_name"
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
            required
          />
        </label>
        <button type="submit">Save settings</button>
        {message ? <p role="status">{message}</p> : null}
        {error ? <p role="alert">{error}</p> : null}
      </form>
      <section>
        <h2>Export and deletion</h2>
        <p>Export and deletion need a recent password confirmation. Invitations stay off.</p>
      </section>
    </main>
  );
}

function isWorkspace(value: unknown): value is { display_name: string; version: number } {
  return Boolean(
    value &&
      typeof value === "object" &&
      "display_name" in value &&
      "version" in value &&
      typeof value.version === "number",
  );
}
