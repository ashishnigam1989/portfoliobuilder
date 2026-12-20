"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { DraftPreview } from "@/components/portfolio-templates/draft-preview";
import { problemMessage, studioClient } from "@/lib/browser-api";

export default function DraftPreviewPage() {
  const params = useParams<{ workspaceId: string; portfolioId: string }>();
  const [document, setDocument] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const workspaceId = params.workspaceId;
    const portfolioId = params.portfolioId;
    if (!workspaceId || !portfolioId) {
      return;
    }
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/preview", {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
      })
      .then((result) => {
        if (!result.response.ok || !isRecord(result.data)) {
          setError("Draft preview failed to load.");
          return;
        }
        setDocument(result.data);
      })
      .catch(() => setError(problemMessage(null)));
  }, [params.portfolioId, params.workspaceId]);

  return (
    <main id="main">
      <h1>Draft preview</h1>
      {error ? <p role="alert">{error}</p> : null}
      {document ? <DraftPreview document={previewShape(document)} /> : null}
    </main>
  );
}

function previewShape(value: Record<string, unknown>) {
  const identity = isRecord(value.identity) ? value.identity : {};
  const tokens = isRecord(value.theme_tokens) ? value.theme_tokens : {};
  const sections = Array.isArray(value.sections) ? value.sections.filter(isRecord) : [];
  return {
    label: typeof value.label === "string" ? value.label : "Draft preview",
    renderer_key: typeof value.renderer_key === "string" ? value.renderer_key : "",
    identity: {
      full_name: typeof identity.full_name === "string" ? identity.full_name : "",
      headline: typeof identity.headline === "string" ? identity.headline : "",
    },
    theme_tokens: {
      accent_hex: typeof tokens.accent_hex === "string" ? tokens.accent_hex : null,
      density: typeof tokens.density === "string" ? tokens.density : "COMFORTABLE",
    },
    sections: sections.map((section) => ({
      slot_key: typeof section.slot_key === "string" ? section.slot_key : "",
      title: typeof section.title === "string" ? section.title : "",
      items: Array.isArray(section.items)
        ? section.items.filter(isRecord).map((item) => ({
            label: typeof item.label === "string" ? item.label : "",
            is_featured: item.is_featured === true,
          }))
        : [],
    })),
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}
