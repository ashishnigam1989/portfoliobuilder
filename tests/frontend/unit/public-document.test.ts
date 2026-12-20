import { describe, expect, it } from "vitest";

import { classifyHost, decodeSiteKey, publicResolveQuery } from "../../../src/frontend/src/lib/host-class";
import { interpretResolve } from "../../../src/frontend/src/lib/public-document";

describe("public site key", () => {
  it("round-trips a path host into a resolver query without a workspace id", () => {
    const classified = classifyHost({
      host: "portfoliobuilder.example",
      pathname: "/aarav",
      platformDomain: "portfoliobuilder.example",
    });
    expect(classified.siteKey).toBeTruthy();
    const decoded = decodeSiteKey(classified.siteKey ?? "");
    expect(decoded?.mode).toBe("PATH");
    expect(decoded?.host).not.toContain("workspace");
    expect(publicResolveQuery(classified.siteKey ?? "")).toEqual({ mode: "PATH", slug: "aarav" });
  });

  it("round-trips a platform subdomain", () => {
    const classified = classifyHost({
      host: "aarav.portfoliobuilder.example",
      pathname: "/",
      platformDomain: "portfoliobuilder.example",
    });
    expect(publicResolveQuery(classified.siteKey ?? "")).toEqual({
      mode: "SUBDOMAIN",
      slug: "aarav",
    });
  });
});

describe("public snapshot document", () => {
  it("matches the snapshot and emits noindex when robots_index is false", () => {
    const resolution = interpretResolve(200, {
      resolution_outcome: "RESOLVED",
      canonical_url: "https://portfoliobuilder.example/aarav",
      snapshot: {
        template: { renderer_key: "portfolio/developer-minimal@v1" },
        seo: { meta_title: "Aarav Shah", robots_index: false, include_person_json_ld: true },
        identity: {
          full_name: "Aarav Shah",
          headline: "Engineer",
          contact: { public_email: null, phone: null },
          social_links: [],
        },
        sections: [{ slot_key: "EXPERIENCE", title: "Experience", items: [{ label: "Real Co", is_featured: false }] }],
      },
    });
    expect(resolution.kind).toBe("snapshot");
    if (resolution.kind !== "snapshot") {
      return;
    }
    expect(resolution.document.fullName).toBe("Aarav Shah");
    expect(resolution.document.robots).toBe("noindex, nofollow");
    expect(resolution.document.sections[0]?.items[0]?.label).toBe("Real Co");
    expect(JSON.stringify(resolution.document)).not.toContain("draft");
  });

  it("treats unpublished and redirect outcomes without rendering another portfolio", () => {
    expect(interpretResolve(404, { detail: "This page is not available." }).kind).toBe("missing");
    const redirect = interpretResolve(200, {
      resolution_outcome: "REDIRECT",
      http_redirect_status: 308,
      redirect_target_url: "https://portfoliobuilder.example/kabir",
    });
    expect(redirect).toEqual({
      kind: "redirect",
      url: "https://portfoliobuilder.example/kabir",
    });
  });
});
