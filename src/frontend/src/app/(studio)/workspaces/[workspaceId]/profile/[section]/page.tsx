"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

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
            setFullName(result.data.profile.full_name);
            setHeadline(result.data.profile.headline ?? "");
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
      body: { full_name: fullName, headline: headline || null, version },
    });
    if (result.response.ok && isVersion(result.data)) {
      setVersion(result.data.version);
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
        <form onSubmit={saveIdentity}>
          <label htmlFor="full_name">
            Full name
            <input id="full_name" value={fullName} onChange={(event) => setFullName(event.target.value)} required />
          </label>
          <label htmlFor="headline">
            Headline
            <input id="headline" value={headline} onChange={(event) => setHeadline(event.target.value)} />
          </label>
          <button type="submit">Save identity</button>
        </form>
      ) : (
        <>
          <ul>
            {items.length === 0 ? <li>Nothing saved in this section yet.</li> : null}
            {items.map((item) => (
              <li key={item.id}>{item.label}</li>
            ))}
          </ul>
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
  profile: { full_name: string; headline?: string | null; version: number };
} {
  return Boolean(
    value &&
      typeof value === "object" &&
      "profile" in value &&
      value.profile &&
      typeof value.profile === "object" &&
      "full_name" in value.profile &&
      "version" in value.profile,
  );
}

function isVersion(value: unknown): value is { version: number } {
  return Boolean(value && typeof value === "object" && "version" in value && typeof value.version === "number");
}

function isList(value: unknown): value is { items: Array<Record<string, unknown> & { id: string }> } {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}
