"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";
import { CATALOG_FALLBACK } from "@/lib/draft-studio";

type Choice = {
  template_id?: string;
  display_name?: string;
  description?: string;
  latest_version?: { template_version_id?: string; semver?: string };
};

export default function NewPortfolioPage() {
  const params = useParams<{ workspaceId: string }>();
  const router = useRouter();
  const [choices, setChoices] = useState<Choice[]>([]);
  const [title, setTitle] = useState("My portfolio");
  const [versionId, setVersionId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    void studioClient()
      .GET("/api/v1/templates", { params: { query: { template_kind: "PORTFOLIO" } } })
      .then((result) => {
        if (!result.response.ok || !isRecord(result.data) || !Array.isArray(result.data.items)) {
          setError(problemMessage(result.error));
          return;
        }
        const items = result.data.items.filter(isChoice);
        setChoices(items);
        const first = items[0]?.latest_version?.template_version_id;
        if (first) {
          setVersionId(first);
        }
      })
      .catch(() => setError("The template catalog could not be loaded."));
  }, []);

  async function createPortfolio(event: React.FormEvent) {
    event.preventDefault();
    const workspaceId = params.workspaceId;
    if (!workspaceId || !versionId) {
      return;
    }
    setPending(true);
    setError(null);
    const result = await studioClient().POST("/api/v1/workspaces/{workspace_id}/portfolios", {
      params: { path: { workspace_id: workspaceId } },
      body: { title, template_version_id: versionId },
      headers: { "Idempotency-Key": crypto.randomUUID() },
    });
    setPending(false);
    if (!result.response.ok || !isRecord(result.data) || !isRecord(result.data.portfolio)) {
      setError(problemMessage(result.error));
      return;
    }
    const id = result.data.portfolio.id;
    if (typeof id === "string") {
      router.push(`/workspaces/${workspaceId}/portfolios/${id}`);
    }
  }

  return (
    <main id="main">
      <h1>Choose a template</h1>
      <p>{CATALOG_FALLBACK}</p>
      <p>Preview with your profile is available after the draft exists. It is labeled Draft preview.</p>
      {error ? <p role="alert">{error}</p> : null}
      <form onSubmit={(event) => void createPortfolio(event)}>
        <label>
          Portfolio name
          <input value={title} onChange={(event) => setTitle(event.target.value)} required maxLength={140} />
        </label>
        <fieldset>
          <legend>Template</legend>
          {choices.map((choice) => {
            const id = choice.latest_version?.template_version_id ?? "";
            return (
              <label key={id}>
                <input
                  type="radio"
                  name="template"
                  value={id}
                  checked={versionId === id}
                  onChange={() => setVersionId(id)}
                />
                {choice.display_name} {choice.latest_version?.semver}
                <span> Sample headline for this layout. {choice.description}</span>
              </label>
            );
          })}
        </fieldset>
        <button type="submit" disabled={pending || !versionId}>
          Create draft
        </button>
      </form>
    </main>
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}

function isChoice(value: unknown): value is Choice {
  return isRecord(value);
}
