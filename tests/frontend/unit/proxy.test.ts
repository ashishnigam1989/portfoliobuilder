import { describe, expect, it } from "vitest";

import { classifyHost } from "../../../src/frontend/src/lib/host-class";

const platformDomain = "portfoliobuilder.example";

describe("classifyHost", () => {
  it("classifies the app host", () => {
    const result = classifyHost({
      host: "app.portfoliobuilder.example",
      pathname: "/workspaces",
      platformDomain,
    });
    expect(result.hostClass).toBe("APP");
    expect(result.siteKey).toBeNull();
    expect(result.redirectToAppHost).toBe(false);
  });

  it("classifies a platform slug as PATH and keeps reserved paths off that class", () => {
    const published = classifyHost({
      host: "portfoliobuilder.example",
      pathname: "/aarav",
      platformDomain,
    });
    expect(published.hostClass).toBe("PATH");
    expect(published.siteKey).toBeTruthy();

    const reserved = classifyHost({
      host: "portfoliobuilder.example",
      pathname: "/login",
      platformDomain,
    });
    expect(reserved.hostClass).not.toBe("PATH");
    expect(reserved.redirectToAppHost).toBe(true);
  });

  it("classifies a platform subdomain and blocks reserved labels", () => {
    const member = classifyHost({
      host: "aarav.portfoliobuilder.example",
      pathname: "/",
      platformDomain,
    });
    expect(member.hostClass).toBe("SUBDOMAIN");

    const api = classifyHost({
      host: "api.portfoliobuilder.example",
      pathname: "/",
      platformDomain,
    });
    expect(api.hostClass).not.toBe("SUBDOMAIN");
    expect(api.reservedInfrastructure).toBe(true);
  });

  it("classifies custom hosts and apex redirects", () => {
    const custom = classifyHost({
      host: "www.customer.example",
      pathname: "/",
      platformDomain,
    });
    expect(custom.hostClass).toBe("CUSTOM");
    expect(custom.siteKey).not.toContain("workspace");

    const apex = classifyHost({
      host: "customer.example",
      pathname: "/",
      platformDomain,
    });
    expect(apex.hostClass).toBe("APEX_REDIRECT");
  });

  it("treats localhost as the app host", () => {
    const local = classifyHost({
      host: "localhost:3000",
      pathname: "/",
      platformDomain,
    });
    expect(local.hostClass).toBe("APP");
  });
});
