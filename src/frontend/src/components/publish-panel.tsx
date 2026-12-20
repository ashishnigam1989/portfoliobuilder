"use client";

import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";
import { DEFAULT_PLATFORM_DOMAIN } from "@/lib/host-class";

type Reachable = {
  canonical_url?: string | null;
  path_url?: string | null;
  subdomain_url?: string | null;
};

type VersionRow = {
  id: string;
  version_number: number;
  published_at?: string;
};

export function PublishPanel({
  workspaceId,
  portfolioId,
  version,
  visibilityMode,
  onChanged,
}: {
  workspaceId: string;
  portfolioId: string;
  version: number;
  visibilityMode: string;
  onChanged: () => Promise<void>;
}) {
  const domain = process.env.NEXT_PUBLIC_PLATFORM_DOMAIN || DEFAULT_PLATFORM_DOMAIN;
  const [slug, setSlug] = useState("");
  const [pathMode, setPathMode] = useState(true);
  const [subdomainMode, setSubdomainMode] = useState(true);
  const [canonical, setCanonical] = useState<"PATH" | "SUBDOMAIN">("PATH");
  const [metaTitle, setMetaTitle] = useState("");
  const [metaDescription, setMetaDescription] = useState("");
  const [robotsIndex, setRobotsIndex] = useState(true);
  const [includeJsonLd, setIncludeJsonLd] = useState(true);
  const [versions, setVersions] = useState<VersionRow[]>([]);
  const [rollbackTarget, setRollbackTarget] = useState("");
  const [urls, setUrls] = useState<Reachable | null>(null);
  const [check, setCheck] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [pendingSuggestions, setPendingSuggestions] = useState(0);

  useEffect(() => {
    let cancelled = false;
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/slugs", {
        params: { path: { workspace_id: workspaceId } },
      })
      .then((result) => {
        if (cancelled || !result.response.ok || !isRecord(result.data) || !Array.isArray(result.data.items)) {
          return;
        }
        const active = result.data.items.find(
          (item) => isRecord(item) && item.status === "ACTIVE" && item.portfolio_id === portfolioId,
        );
        if (isRecord(active) && typeof active.slug_normalized === "string") {
          setSlug(active.slug_normalized);
          setPathMode(active.enable_path_mode !== false);
          setSubdomainMode(active.enable_subdomain_mode !== false);
        }
      });
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/published-versions", {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
      })
      .then((result) => {
        if (cancelled || !result.response.ok || !isRecord(result.data) || !Array.isArray(result.data.items)) {
          return;
        }
        const rows = result.data.items.filter(isVersion);
        setVersions(rows);
        const first = rows[0];
        if (first) {
          setRollbackTarget(String(first.version_number));
        }
      });
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/ai/suggestions", {
        params: { path: { workspace_id: workspaceId }, query: { status: "PENDING_REVIEW" } },
      })
      .then((result) => {
        if (cancelled || !result.response.ok || !isRecord(result.data) || !Array.isArray(result.data.items)) {
          return;
        }
        setPendingSuggestions(result.data.items.length);
      });
    return () => {
      cancelled = true;
    };
  }, [portfolioId, workspaceId, version]);

  async function checkSlug() {
    const result = await studioClient().GET("/api/v1/workspaces/{workspace_id}/slugs/check", {
      params: { path: { workspace_id: workspaceId }, query: { slug } },
    });
    if (!result.response.ok || !isRecord(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    if (result.data.reason_code === "RESERVED_SYSTEM_HANDLE") {
      setCheck("This address is reserved.");
      return;
    }
    setCheck(result.data.is_available === true ? "Available." : "That address is not available.");
    setError(null);
  }

  async function claimSlug(event: React.FormEvent) {
    event.preventDefault();
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
      {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
        body: { slug, enable_path_mode: pathMode, enable_subdomain_mode: subdomainMode },
        headers: { "Idempotency-Key": crypto.randomUUID() },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage("Address saved. Previous links may redirect for a period.");
    setError(null);
    await onChanged();
  }

  async function saveSeo(event: React.FormEvent) {
    event.preventDefault();
    const result = await studioClient().PATCH(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}",
      {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
        body: {
          version,
          canonical_url_mode: canonical,
          seo_settings: {
            schema_version: 1,
            meta_title: metaTitle || null,
            meta_description: metaDescription || null,
            robots_index: robotsIndex,
            include_person_json_ld: includeJsonLd,
          },
        },
        headers: { "If-Match": `"v${version}"` },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage("Search settings saved on the draft. The live site stays on the current published version until you republish.");
    setError(null);
    await onChanged();
  }

  async function publish() {
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/publish",
      {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
        body: { version },
        headers: { "If-Match": `"v${version}"`, "Idempotency-Key": crypto.randomUUID() },
      },
    );
    if (!result.response.ok || !isRecord(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    const published = isRecord(result.data.published_version) ? result.data.published_version : {};
    const reachable = isRecord(result.data.reachable_urls) ? result.data.reachable_urls : null;
    setUrls(reachable);
    setMessage(
      `Live version ${String(published.version_number ?? "")} is public. Further edits stay in draft until you republish.`,
    );
    setError(null);
    await onChanged();
  }

  async function unpublish() {
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/unpublish",
      {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
        body: { version },
        headers: { "If-Match": `"v${version}"` },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setUrls(null);
    setMessage("The public URL will stop showing this portfolio. Your draft stays in the workspace.");
    setError(null);
    await onChanged();
  }

  async function rollback() {
    const source = Number(rollbackTarget);
    if (!source) {
      return;
    }
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/rollback",
      {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
        body: { version, source_version_number: source },
        headers: { "If-Match": `"v${version}"`, "Idempotency-Key": crypto.randomUUID() },
      },
    );
    if (!result.response.ok || !isRecord(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    const published = isRecord(result.data.published_version) ? result.data.published_version : {};
    setMessage(`Published version ${rollbackTarget} again as version ${String(published.version_number ?? "")}.`);
    setError(null);
    await onChanged();
  }

  const live = visibilityMode === "PUBLISHED_PUBLIC";
  return (
    <section aria-label="Publishing">
      <h2>Publishing</h2>
      {pendingSuggestions > 0 ? (
        <p>
          {pendingSuggestions} suggestion(s) are waiting for review. Publishing uses the saved text.{" "}
          <a href={`/workspaces/${workspaceId}/ai`}>Review suggestions</a>
        </p>
      ) : null}
      <p>
        Path address https://{domain}/{slug || "your-name"} and subdomain https://{slug || "your-name"}.{domain}.
        Custom domains are not part of this release.
      </p>
      {live ? <p>Live version is public. Further edits stay in draft until you republish.</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {message ? <p role="status">{message}</p> : null}
      <form onSubmit={(event) => void claimSlug(event)}>
        <label>
          Public address
          <input
            value={slug}
            onChange={(event) => setSlug(event.target.value.toLowerCase())}
            minLength={3}
            maxLength={40}
            pattern="[a-z0-9]+(-[a-z0-9]+)*"
          />
        </label>
        <button type="button" onClick={() => void checkSlug()}>
          Check availability
        </button>
        {check ? <p>{check}</p> : null}
        <label>
          <input type="checkbox" checked={pathMode} onChange={(event) => setPathMode(event.target.checked)} />
          Serve the path address
        </label>
        <label>
          <input
            type="checkbox"
            checked={subdomainMode}
            onChange={(event) => setSubdomainMode(event.target.checked)}
          />
          Also serve the subdomain
        </label>
        <button type="submit">Claim address</button>
      </form>
      <form onSubmit={(event) => void saveSeo(event)}>
        <fieldset>
          <legend>Search card</legend>
          <p>Draft card preview</p>
          <label>
            Preferred canonical URL
            <select
              value={canonical}
              onChange={(event) => setCanonical(event.target.value === "SUBDOMAIN" ? "SUBDOMAIN" : "PATH")}
            >
              <option value="PATH">Path</option>
              <option value="SUBDOMAIN">Subdomain</option>
            </select>
          </label>
          <label>
            Title ({metaTitle.length}/70)
            <input value={metaTitle} maxLength={70} onChange={(event) => setMetaTitle(event.target.value)} />
          </label>
          <label>
            Description ({metaDescription.length}/160)
            <textarea
              value={metaDescription}
              maxLength={160}
              onChange={(event) => setMetaDescription(event.target.value)}
            />
          </label>
          <label>
            <input
              type="checkbox"
              checked={robotsIndex}
              onChange={(event) => setRobotsIndex(event.target.checked)}
            />
            Allow search engines to index this portfolio
          </label>
          <label>
            <input
              type="checkbox"
              checked={includeJsonLd}
              onChange={(event) => setIncludeJsonLd(event.target.checked)}
            />
            Include person structured data
          </label>
        </fieldset>
        <button type="submit">Save search settings</button>
      </form>
      <p>
        {live
          ? "Replace the live site with the current draft as the next version."
          : "Publish the current draft."}
      </p>
      <button type="button" onClick={() => void publish()}>
        Publish
      </button>
      <p>The public URL will stop showing this portfolio. Your draft stays in the workspace.</p>
      <button type="button" onClick={() => void unpublish()}>
        Unpublish
      </button>
      {versions.length > 0 ? (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void rollback();
          }}
        >
          <label>
            Publish version
            <select value={rollbackTarget} onChange={(event) => setRollbackTarget(event.target.value)}>
              {versions.map((row) => (
                <option key={row.id} value={row.version_number}>
                  {row.version_number}
                </option>
              ))}
            </select>
            again as the next version.
          </label>
          <button type="submit">Roll back</button>
        </form>
      ) : null}
      {urls ? (
        <ul>
          {urls.path_url ? <li>{urls.path_url}</li> : null}
          {urls.subdomain_url ? <li>{urls.subdomain_url}</li> : null}
        </ul>
      ) : null}
    </section>
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}

function isVersion(value: unknown): value is VersionRow {
  return isRecord(value) && typeof value.id === "string" && typeof value.version_number === "number";
}
