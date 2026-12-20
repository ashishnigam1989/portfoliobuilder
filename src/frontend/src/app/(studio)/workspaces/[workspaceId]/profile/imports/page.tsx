"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

export default function ProfileImportPage() {
  const params = useParams<{ workspaceId: string }>();
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function stageImport() {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    setError(null);
    const result = await studioClient().POST("/api/v1/workspaces/{workspace_id}/profile/imports", {
      params: { path: { workspace_id: workspaceId } },
      body: {
        import_source_type: "RESUME_PDF_MEDIA",
        source_media_id: "00000000-0000-7000-8000-000000000000",
      },
    });
    if (result.response.status === 403) {
      setMessage(
        "Reviewed resume import is not enabled. Staging does not add employers, education, or any other profile items.",
      );
      setError(problemMessage(result.error));
      return;
    }
    setError(problemMessage(result.error));
  }

  return (
    <main id="main">
      <h1>Resume import</h1>
      <p>
        Import stays off while that product question is open. A staged review would not change your
        profile until you commit it, and discard would change nothing.
      </p>
      <button type="button" onClick={() => void stageImport()}>
        Try to stage an import
      </button>
      {message ? <p role="status">{message}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      <p>
        <Link href={`/workspaces/${params.workspaceId}/profile`}>Back to profile</Link>
      </p>
    </main>
  );
}
