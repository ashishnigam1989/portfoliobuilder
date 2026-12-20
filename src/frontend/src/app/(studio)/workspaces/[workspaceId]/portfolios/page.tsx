"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

type Card = {
  id?: string;
  title?: string;
  template_display_name?: string;
  semver?: string;
  visibility_mode?: string;
  primary_live_url?: string | null;
};

export default function PortfolioListPage() {
  const params = useParams<{ workspaceId: string }>();
  const [items, setItems] = useState<Card[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/portfolios", {
        params: { path: { workspace_id: workspaceId } },
      })
      .then((result) => {
        if (!result.response.ok || !isRecord(result.data) || !Array.isArray(result.data.items)) {
          setError(problemMessage(result.error));
          return;
        }
        setItems(result.data.items.filter(isCard));
      })
      .catch(() => setError("Portfolios could not be loaded."));
  }, [params.workspaceId]);

  return (
    <main id="main">
      <h1>Portfolios</h1>
      <p>
        <Link href={`/workspaces/${params.workspaceId}/portfolios/new`}>Create portfolio</Link>
      </p>
      {error ? <p role="alert">{error}</p> : null}
      {items.length === 0 ? <p>No draft yet.</p> : null}
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            <Link href={`/workspaces/${params.workspaceId}/portfolios/${item.id}`}>{item.title}</Link>
            <p>
              {item.template_display_name} {item.semver}. {item.visibility_mode}.{" "}
              {item.primary_live_url ?? "No public URL yet."}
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
