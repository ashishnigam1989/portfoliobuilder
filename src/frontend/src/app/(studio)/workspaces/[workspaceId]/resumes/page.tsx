"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

type Card = {
  id?: string;
  title?: string;
  target_role_title?: string | null;
  template_display_name?: string;
  semver?: string;
  latest_version_label?: string | null;
};

export default function ResumeListPage() {
  const params = useParams<{ workspaceId: string }>();
  const [items, setItems] = useState<Card[]>([]);
  const [role, setRole] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [billingHref, setBillingHref] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function load() {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    const result = await studioClient().GET("/api/v1/workspaces/{workspace_id}/resumes", {
      params: { path: { workspace_id: workspaceId } },
    });
    if (!result.response.ok || !isRecord(result.data) || !Array.isArray(result.data.items)) {
      setError(problemMessage(result.error));
      return;
    }
    setItems(result.data.items.filter(isCard));
  }

  useEffect(() => {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/resumes", {
        params: { path: { workspace_id: workspaceId } },
      })
      .then((result) => {
        if (!result.response.ok || !isRecord(result.data) || !Array.isArray(result.data.items)) {
          setError(problemMessage(result.error));
          return;
        }
        setItems(result.data.items.filter(isCard));
      })
      .catch(() => setError("Resumes could not be loaded."));
  }, [params.workspaceId]);

  async function createResume(event: React.FormEvent) {
    event.preventDefault();
    const workspaceId = params.workspaceId;
    if (!workspaceId || !role.trim()) {
      return;
    }
    setPending(true);
    setError(null);
    setBillingHref(null);
    const result = await studioClient().POST("/api/v1/workspaces/{workspace_id}/resumes", {
      params: { path: { workspace_id: workspaceId } },
      headers: { "Idempotency-Key": crypto.randomUUID() },
      body: { target_role_title: role.trim() },
    });
    setPending(false);
    if (!result.response.ok) {
      const failure: unknown = result.error;
      if (isRecord(failure) && failure.error_code === "ENTITLEMENT_LIMIT_REACHED") {
        setBillingHref(`/workspaces/${workspaceId}/billing`);
      }
      setError(problemMessage(failure));
      return;
    }
    setRole("");
    await load();
  }

  return (
    <main id="main">
      <h1>Resumes</h1>
      <p>Choose items from your profile for this role.</p>
      <form onSubmit={(event) => void createResume(event)}>
        <label>
          Target role
          <input value={role} onChange={(event) => setRole(event.target.value)} required />
        </label>
        <button type="submit" disabled={pending}>
          New resume
        </button>
      </form>
      {error ? <p role="alert">{error}</p> : null}
      {billingHref ? <p><Link href={billingHref}>Review billing</Link></p> : null}
      {items.length === 0 ? <p>No resume yet.</p> : null}
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            <Link href={`/workspaces/${params.workspaceId}/resumes/${item.id}`}>
              {item.target_role_title || item.title}
            </Link>
            <p>
              {item.template_display_name} {item.semver}.{" "}
              {item.latest_version_label ? `Latest version ${item.latest_version_label}.` : "No saved version yet."}
            </p>
          </li>
        ))}
      </ul>
    </main>
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}

function isCard(value: unknown): value is Card {
  return isRecord(value);
}
