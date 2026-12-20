"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { SuggestionReview } from "@/components/suggestion-review";
import { SectionSuggestions } from "@/components/section-suggestions";
import {
  TONE_PRESETS,
  type SuggestionView,
  type TonePreset,
  canImprove,
  docFromPlain,
  isSuggestion,
  plainFromDoc,
} from "@/lib/ai-review";
import { problemMessage, studioClient } from "@/lib/browser-api";
import { createSectionItem, listSection } from "@/lib/profile-api";
import { sectionBySlug } from "@/lib/profile-sections";

const FORMS: Record<string, { fields: { name: string; label: string; required?: boolean }[] }> = {
  experiences: {
    fields: [
      { name: "role_title", label: "Role", required: true },
      { name: "organization_name", label: "Organization", required: true },
      { name: "start_year_month", label: "Start (YYYY-MM)", required: true },
      { name: "end_year_month", label: "End (YYYY-MM)" },
    ],
  },
  educations: {
    fields: [
      { name: "institution_name", label: "Institution", required: true },
      { name: "credential_type", label: "Credential", required: true },
    ],
  },
  skills: { fields: [{ name: "name", label: "Skill", required: true }] },
  projects: { fields: [{ name: "title", label: "Title", required: true }] },
  certifications: {
    fields: [
      { name: "name", label: "Name", required: true },
      { name: "issuing_organization", label: "Issuer", required: true },
    ],
  },
  publications: { fields: [{ name: "title", label: "Title", required: true }] },
  achievements: { fields: [{ name: "title", label: "Title", required: true }] },
  services: { fields: [{ name: "service_title", label: "Service", required: true }] },
  testimonials: {
    fields: [
      { name: "author_name", label: "Author", required: true },
      { name: "quote_text", label: "Quote", required: true },
    ],
  },
  "custom-sections": { fields: [{ name: "section_title", label: "Section title", required: true }] },
  "social-links": {
    fields: [
      { name: "url", label: "URL", required: true },
    ],
  },
};

export default function ProfileSectionPage() {
  const params = useParams<{ workspaceId: string; section: string }>();
  const section = sectionBySlug(params.section ?? "");
  const [items, setItems] = useState<Array<{ id: string; label: string }>>([]);
  const [fullName, setFullName] = useState("");
  const [headline, setHeadline] = useState("");
  const [savedHeadline, setSavedHeadline] = useState("");
  const [summary, setSummary] = useState("");
  const [savedSummary, setSavedSummary] = useState("");
  const [profileId, setProfileId] = useState("");
  const [tone, setTone] = useState<TonePreset>("PROFESSIONAL");
  const [suggestion, setSuggestion] = useState<SuggestionView | null>(null);
  const [version, setVersion] = useState(1);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const workspaceId = params.workspaceId;
    const slug = params.section;
    if (!workspaceId || !slug) {
      return;
    }
    if (slug === "identity") {
      void studioClient()
        .GET("/api/v1/workspaces/{workspace_id}/profile", {
          params: { path: { workspace_id: workspaceId } },
        })
        .then((result) => {
          if (result.response.ok && isProfile(result.data)) {
            const nextHeadline = result.data.profile.headline ?? "";
            const nextSummary = plainFromDoc(result.data.profile.summary_ast);
            setFullName(result.data.profile.full_name);
            setHeadline(nextHeadline);
            setSavedHeadline(nextHeadline);
            setSummary(nextSummary);
            setSavedSummary(nextSummary);
            setProfileId(result.data.profile.id);
            setVersion(result.data.profile.version);
          }
        });
      return;
    }
    void loadItems(workspaceId, slug);
  }, [params.workspaceId, params.section]);

  async function loadItems(workspaceId: string, slug: string) {
    const result = await listSection(workspaceId, slug);
    if (result.response.ok && isList(result.data)) {
      setItems(result.data.items.map((item) => ({ id: item.id, label: itemLabel(item) })));
    }
  }

  async function saveIdentity(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    setError(null);
    const result = await studioClient().PATCH("/api/v1/workspaces/{workspace_id}/profile", {
      params: { path: { workspace_id: workspaceId } },
      headers: { "If-Match": `"v${version}"` },
      body: {
        full_name: fullName,
        headline: headline || null,
        summary_ast: summary.trim() ? docFromPlain(summary.trim()) : undefined,
        version,
      },
    });
    if (result.response.ok && isVersion(result.data)) {
      setVersion(result.data.version);
      setSavedHeadline(headline);
      setSavedSummary(summary.trim());
      setMessage("Identity saved.");
      return;
    }
    setError(problemMessage(result.error));
  }

  async function addItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const workspaceId = params.workspaceId;
    const slug = params.section;
    if (!workspaceId || !slug) {
      return;
    }
    const form = new FormData(event.currentTarget);
    const body: Record<string, string> = {};
    for (const field of FORMS[slug]?.fields ?? []) {
      const value = String(form.get(field.name) ?? "").trim();
      if (value) {
        body[field.name] = value;
      }
    }
    setError(null);
    const result = await createSectionItem(workspaceId, slug, body);
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage("Saved. The item keeps its id if you edit it later.");
    event.currentTarget.reset();
    await loadItems(workspaceId, slug);
  }

  if (!section) {
    return (
      <main id="main">
        <h1>Unknown section</h1>
        <Link href={`/workspaces/${params.workspaceId}/profile`}>Back to profile</Link>
      </main>
    );
  }

  return (
    <main id="main">
      <h1>{section.title}</h1>
      <p>
        <Link href={`/workspaces/${params.workspaceId}/profile`}>All sections</Link>
      </p>
      {section.slug === "identity" ? (
        <>
        <form onSubmit={saveIdentity}>
          <label htmlFor="full_name">
            Full name
            <input id="full_name" value={fullName} onChange={(event) => setFullName(event.target.value)} required />
          </label>
          <label htmlFor="headline">
            Headline
            <input id="headline" value={headline} onChange={(event) => setHeadline(event.target.value)} />
          </label>
          <label htmlFor="summary">
            Summary
            <textarea id="summary" value={summary} onChange={(event) => setSummary(event.target.value)} rows={5} />
          </label>
          <label htmlFor="tone">
            Tone
            <select id="tone" value={tone} onChange={(event) => setTone(event.target.value as TonePreset)}>
              {TONE_PRESETS.map((preset) => (
                <option key={preset} value={preset}>
                  {preset}
                </option>
              ))}
            </select>
          </label>
          <button type="submit">Save identity</button>
        </form>
        <ImproveSavedField
          workspaceId={params.workspaceId ?? ""}
          profileId={profileId}
          label="headline"
          capability="AI_IMPROVE_HEADLINE"
          fieldKey="headline"
          savedText={savedHeadline}
          dirty={headline !== savedHeadline}
          tone={tone}
          onSuggestion={setSuggestion}
          onError={setError}
        />
        <ImproveSavedField
          workspaceId={params.workspaceId ?? ""}
          profileId={profileId}
          label="summary"
          capability="AI_IMPROVE_SUMMARY"
          fieldKey="summary"
          savedText={savedSummary}
          dirty={summary.trim() !== savedSummary}
          tone={tone}
          onSuggestion={setSuggestion}
          onError={setError}
        />
        {suggestion ? (
          <SuggestionReview
            workspaceId={params.workspaceId ?? ""}
            suggestion={suggestion}
            onClose={() => setSuggestion(null)}
            onDecided={(status, nextText) => {
              setMessage(status);
              if (nextText && suggestion.target.target_field_key === "headline") {
                setHeadline(nextText);
                setSavedHeadline(nextText);
              }
              if (nextText && suggestion.target.target_field_key === "summary") {
                setSummary(nextText);
                setSavedSummary(nextText);
              }
            }}
          />
        ) : null}
        </>
      ) : (
        <>
          <ul>
            {items.length === 0 ? <li>Nothing saved in this section yet.</li> : null}
            {items.map((item) => (
              <li key={item.id}>{item.label}</li>
            ))}
          </ul>
          <SectionSuggestions workspaceId={params.workspaceId ?? ""} section={section.slug} />
          <form onSubmit={addItem}>
            {(FORMS[section.slug]?.fields ?? []).map((field) => (
              <label key={field.name} htmlFor={field.name}>
                {field.label}
                <input id={field.name} name={field.name} required={field.required} />
              </label>
            ))}
            <button type="submit">Add {section.title.toLowerCase()}</button>
          </form>
        </>
      )}
      {message ? <p role="status">{message}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
    </main>
  );
}

function itemLabel(item: Record<string, unknown>): string {
  for (const key of [
    "role_title",
    "institution_name",
    "name",
    "title",
    "service_title",
    "author_name",
    "section_title",
    "platform",
  ]) {
    const value = item[key];
    if (typeof value === "string" && value) {
      return value;
    }
  }
  return typeof item.id === "string" ? item.id : "Item";
}

function isProfile(value: unknown): value is {
  profile: {
    id: string;
    full_name: string;
    headline?: string | null;
    summary_ast?: unknown;
    version: number;
  };
} {
  return Boolean(
    value &&
      typeof value === "object" &&
      "profile" in value &&
      value.profile &&
      typeof value.profile === "object" &&
      "id" in value.profile &&
      "full_name" in value.profile &&
      "version" in value.profile,
  );
}

function ImproveSavedField({
  workspaceId,
  profileId,
  label,
  capability,
  fieldKey,
  savedText,
  dirty,
  tone,
  onSuggestion,
  onError,
}: {
  workspaceId: string;
  profileId: string;
  label: string;
  capability: "AI_IMPROVE_HEADLINE" | "AI_IMPROVE_SUMMARY";
  fieldKey: "headline" | "summary";
  savedText: string;
  dirty: boolean;
  tone: TonePreset;
  onSuggestion: (suggestion: SuggestionView) => void;
  onError: (message: string) => void;
}) {
  const ready = canImprove(savedText) && !dirty && profileId.length > 0;
  async function improve() {
    const result = await studioClient().POST("/api/v1/workspaces/{workspace_id}/ai/suggestions", {
      params: { path: { workspace_id: workspaceId } },
      headers: { "Idempotency-Key": crypto.randomUUID() },
      body: {
        capability_key: capability,
        target_domain: "PROFILE",
        target_parent_id: profileId,
        target_entity_type: "PROFILE_ROOT",
        target_entity_id: profileId,
        target_field_key: fieldKey,
        tone_preset: tone,
        execution_mode: "SYNC_WITH_FALLBACK",
      },
    });
    if (result.response.ok && isSuggestion(result.data)) {
      onSuggestion(result.data);
      return;
    }
    onError(problemMessage(result.error));
  }
  return (
    <p>
      {!canImprove(savedText) ? (
        <span>Add at least 15 characters of your own notes before Improve {label}.</span>
      ) : null}
      {dirty ? <span> Save this field before requesting a suggestion.</span> : null}{" "}
      <button type="button" onClick={() => void improve()} disabled={!ready}>
        Improve {label}
      </button>
    </p>
  );
}

function isVersion(value: unknown): value is { version: number } {
  return Boolean(value && typeof value === "object" && "version" in value && typeof value.version === "number");
}

function isList(value: unknown): value is { items: Array<Record<string, unknown> & { id: string }> } {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}
