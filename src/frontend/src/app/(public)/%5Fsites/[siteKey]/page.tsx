import type { Metadata } from "next";
import { notFound, permanentRedirect } from "next/navigation";
import { cache } from "react";

import { PublicPortfolio } from "@/components/portfolio-templates/public-portfolio";
import { createPublicClient } from "@/lib/api-client/client";
import { DEFAULT_PLATFORM_DOMAIN, publicResolveQuery } from "@/lib/host-class";
import { interpretResolve } from "@/lib/public-document";

function apiBase(): string {
  return process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
}

function platformDomain(): string {
  return process.env.NEXT_PUBLIC_PLATFORM_DOMAIN || DEFAULT_PLATFORM_DOMAIN;
}

const loadResolution = cache(async (siteKey: string) => {
  const query = publicResolveQuery(siteKey);
  if (!query) {
    return { kind: "missing" as const };
  }
  const client = createPublicClient(apiBase());
  const result = await client.GET("/api/v1/public/portfolios/resolve", {
    params: {
      query: {
        mode: query.mode,
        slug: query.slug,
        hostname: query.hostname,
      },
    },
    cache: "no-store",
  });
  return interpretResolve(result.response.status, result.data);
});

export async function generateMetadata({
  params,
}: {
  params: Promise<{ siteKey: string }>;
}): Promise<Metadata> {
  const { siteKey } = await params;
  const resolution = await loadResolution(siteKey);
  if (resolution.kind !== "snapshot") {
    return { title: "Not available", robots: { index: false, follow: false } };
  }
  const document = resolution.document;
  return {
    title: document.title,
    description: document.description || undefined,
    alternates: document.canonicalUrl ? { canonical: document.canonicalUrl } : undefined,
    robots: document.robotsIndex
      ? { index: true, follow: true }
      : { index: false, follow: false },
    openGraph: {
      title: document.title,
      description: document.description || undefined,
      url: document.canonicalUrl || undefined,
      type: "profile",
    },
  };
}

export default async function PublicSitePage({
  params,
}: {
  params: Promise<{ siteKey: string }>;
}) {
  const { siteKey } = await params;
  const resolution = await loadResolution(siteKey);
  if (resolution.kind === "redirect") {
    permanentRedirect(resolution.url);
  }
  if (resolution.kind !== "snapshot") {
    notFound();
  }
  const domain = platformDomain();
  return (
    <PublicPortfolio document={resolution.document} abuseUrl={`https://app.${domain}/abuse`} />
  );
}
