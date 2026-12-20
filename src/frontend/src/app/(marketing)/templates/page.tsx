"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";
import { CATALOG_FALLBACK, catalogIsReferenceData } from "@/lib/draft-studio";

type Card = {
  slug?: string;
  display_name?: string;
  description?: string;
  persona_category?: string;
  template_kind?: string;
  latest_version?: { semver?: string };
  sample_headline?: string;
};

export default function TemplateGalleryPage() {
  const [note, setNote] = useState(CATALOG_FALLBACK);
  const [items, setItems] = useState<Card[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void studioClient()
      .GET("/api/v1/templates", { params: { query: { template_kind: "PORTFOLIO" } } })
      .then((result) => {
        if (!result.response.ok || !isRecord(result.data)) {
          setError(problemMessage(result.error));
          return;
        }
        const apiNote = result.data.catalog_note;
        if (typeof apiNote === "string" && catalogIsReferenceData(apiNote)) {
          setNote(apiNote);
        }
        if (Array.isArray(result.data.items)) {
          setItems(result.data.items.filter(isRecord));
        }
      })
      .catch(() => setError("The template catalog could not be loaded."));
  }, []);

  return (
    <main>
      <h1>Templates</h1>
      <p>{note}</p>
      <p>Cards show schema names and a sample fixture. They are not HTML from the server.</p>
      {error ? <p role="alert">{error}</p> : null}
      <ul>
        {items.map((item) => (
          <li key={item.slug}>
            <h2>
              <Link href={`/templates/${item.slug}`}>{text(item.display_name)}</Link>
            </h2>
            <p>
              {text(item.persona_category)} · {text(item.latest_version?.semver)}
            </p>
            <p>{text(item.description)}</p>
            <p>Sample headline for this layout</p>
          </li>
        ))}
      </ul>
    </main>
  );
}

function isRecord(value: unknown): value is Card & Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}
