/**
 * Public document decisions from a resolver payload.
 * The page renders only this snapshot. Draft fields are not accepted.
 */

export type PublicSection = {
  slot_key: string;
  title: string;
  items: { label: string; is_featured: boolean }[];
  summary: boolean;
};

export type PublicDocument = {
  fullName: string;
  headline: string;
  canonicalUrl: string;
  title: string;
  description: string;
  robots: "index, follow" | "noindex, nofollow";
  robotsIndex: boolean;
  includePersonJsonLd: boolean;
  email: string | null;
  phone: string | null;
  sameAs: string[];
  sections: PublicSection[];
  rendererKey: string;
};

export type PublicNavigation =
  | { kind: "missing" }
  | { kind: "redirect"; url: string }
  | { kind: "snapshot"; document: PublicDocument };

function record(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object" && !Array.isArray(value));
}

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

export function interpretResolve(status: number, body: unknown): PublicNavigation {
  if (status !== 200 || !record(body)) {
    return { kind: "missing" };
  }
  if (body.resolution_outcome === "REDIRECT" && typeof body.redirect_target_url === "string") {
    return { kind: "redirect", url: body.redirect_target_url };
  }
  if (body.resolution_outcome !== "RESOLVED" || !record(body.snapshot)) {
    return { kind: "missing" };
  }
  const snapshot = body.snapshot;
  const identity = record(snapshot.identity) ? snapshot.identity : {};
  const contact = record(identity.contact) ? identity.contact : {};
  const seo = record(snapshot.seo) ? snapshot.seo : {};
  const fullName = text(identity.full_name) || "Portfolio";
  const headline = text(identity.headline);
  const canonicalUrl = text(body.canonical_url);
  const title = text(seo.meta_title) || [fullName, headline].filter(Boolean).join(" - ");
  const description = text(seo.meta_description);
  const robotsIndex = seo.robots_index !== false;
  const social = Array.isArray(identity.social_links) ? identity.social_links : [];
  const sections = Array.isArray(snapshot.sections) ? snapshot.sections : [];
  return {
    kind: "snapshot",
    document: {
      fullName,
      headline,
      canonicalUrl,
      title,
      description,
      robots: robotsIndex ? "index, follow" : "noindex, nofollow",
      robotsIndex,
      includePersonJsonLd: seo.include_person_json_ld !== false,
      email: text(contact.public_email) || null,
      phone: text(contact.phone) || null,
      sameAs: social
        .filter(record)
        .map((link) => text(link.url))
        .filter(Boolean),
      rendererKey: text(snapshot.template && record(snapshot.template) ? snapshot.template.renderer_key : ""),
      sections: sections.filter(record).map((section) => ({
        slot_key: text(section.slot_key),
        title: text(section.title),
        summary: section.slot_key === "SUMMARY",
        items: Array.isArray(section.items)
          ? section.items.filter(record).map((item) => ({
              label: text(item.label),
              is_featured: item.is_featured === true,
            }))
          : [],
      })),
    },
  };
}

export function personJsonLd(document: PublicDocument): Record<string, unknown> | null {
  if (!document.includePersonJsonLd) {
    return null;
  }
  const payload: Record<string, unknown> = {
    "@context": "https://schema.org",
    "@type": "Person",
    name: document.fullName,
    url: document.canonicalUrl,
    jobTitle: document.headline,
    sameAs: document.sameAs,
  };
  if (document.email) {
    payload.email = document.email;
  }
  if (document.phone) {
    payload.telephone = document.phone;
  }
  return payload;
}
