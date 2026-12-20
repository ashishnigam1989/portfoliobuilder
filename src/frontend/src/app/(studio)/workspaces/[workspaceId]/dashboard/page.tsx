"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { studioClient } from "@/lib/browser-api";

export default function WorkspaceDashboardPage() {
  const params = useParams<{ workspaceId: string }>();
  const [name, setName] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}", { params: { path: { workspace_id: workspaceId } } })
      .then((result) => {
        if (result.response.ok && result.data && isWorkspace(result.data)) {
          setName(result.data.display_name);
          return;
        }
        setError("This workspace was not found.");
      })
      .catch(() => setError("This workspace was not found."));
  }, [params.workspaceId]);

  return (
    <main id="main">
      <h1>{name ?? "Workspace"}</h1>
      <p>Your personal workspace is ready. Add the career facts you already have.</p>
      {error ? <p role="alert">{error}</p> : null}
      <nav aria-label="Workspace">
        <Link href={`/workspaces/${params.workspaceId}/profile`}>Profile</Link>
        <Link href={`/workspaces/${params.workspaceId}/media`}>Media</Link>
        <Link href="/onboarding">Profile setup</Link>
        <Link href={`/workspaces/${params.workspaceId}/settings`}>Settings</Link>
        <Link href="/workspaces">All workspaces</Link>
        <Link href="/account">Account</Link>
      </nav>
    </main>
  );
}

function isWorkspace(value: unknown): value is { display_name: string } {
  return Boolean(value && typeof value === "object" && "display_name" in value);
}
