"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { currentCsrfToken, problemMessage, studioClient } from "@/lib/browser-api";

const PURPOSES = ["AVATAR", "PROJECT_VISUAL", "CERT_BADGE", "TESTIMONIAL_AVATAR", "RESUME_IMPORT_DOC"] as const;

export default function MediaLibraryPage() {
  const params = useParams<{ workspaceId: string }>();
  const [items, setItems] = useState<Array<{ id: string; status: string; filename: string }>>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    void refresh(workspaceId);
  }, [params.workspaceId]);

  async function refresh(workspaceId: string) {
    const result = await studioClient().GET("/api/v1/workspaces/{workspace_id}/media", {
      params: { path: { workspace_id: workspaceId } },
    });
    if (result.response.ok && isList(result.data)) {
      setItems(
        result.data.items.map((item) => ({
          id: String(item.id),
          status: String(item.status),
          filename: String(item.original_filename),
        })),
      );
    }
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const workspaceId = params.workspaceId;
    const form = event.currentTarget;
    const fileInput = form.elements.namedItem("file");
    const purposeInput = form.elements.namedItem("purpose");
    if (!workspaceId || !(fileInput instanceof HTMLInputElement) || !fileInput.files?.[0]) {
      return;
    }
    const file = fileInput.files[0];
    const purpose = purposeInput instanceof HTMLSelectElement ? purposeInput.value : "PROJECT_VISUAL";
    setError(null);
    const intent = await studioClient().POST("/api/v1/workspaces/{workspace_id}/media/upload-intents", {
      params: { path: { workspace_id: workspaceId } },
      headers: { "Idempotency-Key": crypto.randomUUID() },
      body: {
        purpose: purpose as (typeof PURPOSES)[number],
        original_filename: file.name,
        declared_mime_type: file.type || "application/octet-stream",
        size_bytes: file.size,
      },
    });
    if (!intent.response.ok || !isIntent(intent.data)) {
      setError(problemMessage(intent.error));
      return;
    }
    const bytes = await fetch(intent.data.presigned_upload_url, {
      method: "PUT",
      credentials: "include",
      headers: {
        "Content-Type": file.type,
        "X-CSRF-Token": currentCsrfToken() ?? "",
      },
      body: file,
    });
    if (!bytes.ok) {
      setError("The file could not be stored.");
      return;
    }
    const completed = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/media/{media_id}/complete",
      { params: { path: { workspace_id: workspaceId, media_id: intent.data.media_id } } },
    );
    if (!completed.response.ok) {
      setError(problemMessage(completed.error));
      return;
    }
    setMessage("Upload is being checked. A mismatched file stays quarantined.");
    window.setTimeout(() => void refresh(workspaceId), 800);
    form.reset();
  }

  return (
    <main id="main">
      <h1>Media library</h1>
      <p>Files stay private until they pass a magic-byte check. Quarantined files are not public.</p>
      <form onSubmit={upload}>
        <label htmlFor="purpose">
          Purpose
          <select id="purpose" name="purpose" defaultValue="PROJECT_VISUAL">
            {PURPOSES.map((purpose) => (
              <option key={purpose} value={purpose}>
                {purpose.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <label htmlFor="file">
          File
          <input id="file" name="file" type="file" required />
        </label>
        <button type="submit">Upload</button>
      </form>
      <ul>
        {items.length === 0 ? <li>No files yet.</li> : null}
        {items.map((item) => (
          <li key={item.id}>
            {item.filename}: {item.status}
          </li>
        ))}
      </ul>
      {message ? <p role="status">{message}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      <p>
        <Link href={`/workspaces/${params.workspaceId}/profile`}>Back to profile</Link>
      </p>
    </main>
  );
}

function isList(value: unknown): value is { items: Array<Record<string, unknown>> } {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}

function isIntent(value: unknown): value is { media_id: string; presigned_upload_url: string } {
  return Boolean(
    value &&
      typeof value === "object" &&
      "media_id" in value &&
      "presigned_upload_url" in value &&
      typeof value.media_id === "string" &&
      typeof value.presigned_upload_url === "string",
  );
}
