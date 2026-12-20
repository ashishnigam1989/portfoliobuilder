"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";
import { CATALOG_FALLBACK } from "@/lib/draft-studio";

export default function TemplateDetailPage() {
  const params = useParams<{ slug: string }>();
  const [name, setName] = useState("Template");
  const [note, setNote] = useState(CATALOG_FALLBACK);
  const [slots, setSlots] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params.slug) {
      return;
    }
    void studioClient()
      .GET("/api/v1/templates/{template_slug_or_id}", {
        params: { path: { template_slug_or_id: params.slug } },
      })
      .then((result) => {
        if (!result.response.ok || !isRecord(result.data)) {
          setError(problemMessage(result.error));
          return;
        }
        if (typeof result.data.display_name === "string") {
          setName(result.data.display_name);
        }
        if (typeof result.data.catalog_note === "string") {
          setNote(result.data.catalog_note);
        }
        const version = isRecord(result.data.version) ? result.data.version : null;
        const schema = version && isRecord(version.slot_schema) ? version.slot_schema : null;
        const supported = schema?.supported_slots;
        if (Array.isArray(supported)) {
          setSlots(supported.filter((item): item is string => typeof item === "string"));
        }
      })
      .catch(() => setError("That template could not be loaded."));
  }, [params.slug]);

  return (
    <main>
      <h1>{name}</h1>
      <p>{note}</p>
      <p>Supported sections are schema slots, not a custom page.</p>
      {error ? <p role="alert">{error}</p> : null}
      <ul>
        {slots.map((slot) => (
          <li key={slot}>{slot}</li>
        ))}
      </ul>
      <p>
        <Link href="/templates">All templates</Link>
      </p>
    </main>
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}
