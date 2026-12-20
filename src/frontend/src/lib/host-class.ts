/**
 * Host classification for Mode A, Mode B, and custom domains (DOC-P6-01).
 *
 * `{platform-domain}` stays a parameter (`OQ-PROD-01`). M0 does not call the
 * public resolver. M4 replaces the unpublished rewrite with that resolver.
 */

export const DEFAULT_PLATFORM_DOMAIN = "portfoliobuilder.example";

export const RESERVED_PATH_SEGMENTS = [
  "www",
  "api",
  "app",
  "admin",
  "auth",
  "login",
  "signup",
  "register",
  "logout",
  "dashboard",
  "workspace",
  "workspaces",
  "profile",
  "portfolios",
  "resumes",
  "templates",
  "static",
  "assets",
  "media",
  "cdn",
  "docs",
  "blog",
  "pricing",
  "support",
  "status",
  "health",
  "webhooks",
  "terms",
  "privacy",
  "abuse",
  ".well-known",
  "robots.txt",
  "sitemap.xml",
  "favicon.ico",
] as const;

export const RESERVED_SUBDOMAINS = [
  "www",
  "api",
  "app",
  "admin",
  "auth",
  "static",
  "cdn",
  "mail",
  "smtp",
  "imap",
  "docs",
  "status",
  "staging",
  "dev",
  "preview",
  "billing",
  "support",
] as const;

const RESERVED_PATHS = new Set<string>(RESERVED_PATH_SEGMENTS);
const RESERVED_SUBDOMAIN_LABELS = new Set<string>(RESERVED_SUBDOMAINS);

export type HostClass = "APP" | "PATH" | "SUBDOMAIN" | "CUSTOM" | "APEX_REDIRECT";

export interface HostClassification {
  hostClass: HostClass;
  /** Opaque rewrite key. Not a workspace id and not an authorization input. */
  siteKey: string | null;
  redirectToAppHost: boolean;
  reservedInfrastructure: boolean;
}

export interface ClassifyHostInput {
  host: string;
  pathname: string;
  platformDomain?: string;
}

function normalizeHost(host: string): string {
  const trimmed = host.trim().toLowerCase().replace(/\.$/, "");
  if (trimmed.startsWith("[")) {
    const end = trimmed.indexOf("]");
    return end === -1 ? trimmed : trimmed.slice(0, end + 1);
  }
  return trimmed.replace(/:\d+$/, "");
}

function fromBase64Url(value: string): string {
  const padded = value.replaceAll("-", "+").replaceAll("_", "/").padEnd(Math.ceil(value.length / 4) * 4, "=");
  const binary = atob(padded);
  const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

export function decodeSiteKey(siteKey: string): { mode: HostClass; host: string; pathname: string } | null {
  try {
    const decoded = fromBase64Url(siteKey);
    const first = decoded.indexOf(":");
    const second = decoded.indexOf(":", first + 1);
    if (first <= 0 || second <= first) {
      return null;
    }
    const mode = decoded.slice(0, first);
    if (mode !== "PATH" && mode !== "SUBDOMAIN" && mode !== "CUSTOM" && mode !== "APEX_REDIRECT") {
      return null;
    }
    return {
      mode,
      host: decoded.slice(first + 1, second),
      pathname: decoded.slice(second + 1),
    };
  } catch {
    return null;
  }
}

export function publicResolveQuery(siteKey: string): {
  mode: "PATH" | "SUBDOMAIN" | "CUSTOM_DOMAIN";
  slug?: string;
  hostname?: string;
} | null {
  const decoded = decodeSiteKey(siteKey);
  if (!decoded) {
    return null;
  }
  if (decoded.mode === "PATH") {
    const slug = singleSegment(decoded.pathname);
    return slug ? { mode: "PATH", slug } : null;
  }
  if (decoded.mode === "SUBDOMAIN") {
    const label = decoded.host.split(".")[0];
    return label ? { mode: "SUBDOMAIN", slug: label } : null;
  }
  return { mode: "CUSTOM_DOMAIN", hostname: decoded.host };
}

function toBase64Url(value: string): string {
  const bytes = new TextEncoder().encode(value);
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
}

function buildSiteKey(mode: HostClass, host: string, pathname: string): string {
  return toBase64Url(`${mode}:${host}:${pathname}`);
}

function singleSegment(pathname: string): string | null {
  const trimmed = pathname.length > 1 && pathname.endsWith("/") ? pathname.slice(0, -1) : pathname;
  const segments = trimmed.split("/").filter((segment) => segment.length > 0);
  if (segments.length !== 1) {
    return null;
  }
  return segments[0].toLowerCase();
}

function appResult(redirectToAppHost = false): HostClassification {
  return {
    hostClass: "APP",
    siteKey: null,
    redirectToAppHost,
    reservedInfrastructure: false,
  };
}

function publicResult(hostClass: HostClass, host: string, pathname: string): HostClassification {
  return {
    hostClass,
    siteKey: buildSiteKey(hostClass, host, pathname),
    redirectToAppHost: false,
    reservedInfrastructure: false,
  };
}

function isLocalAppHost(host: string): boolean {
  return host === "localhost" || host === "127.0.0.1" || host === "[::1]" || host === "app.localhost";
}

export function classifyHost(input: ClassifyHostInput): HostClassification {
  const platform = normalizeHost(input.platformDomain || DEFAULT_PLATFORM_DOMAIN);
  const host = normalizeHost(input.host);
  const pathname = input.pathname.startsWith("/") ? input.pathname : `/${input.pathname}`;

  if (isLocalAppHost(host)) {
    return appResult();
  }

  if (host.endsWith(".localhost")) {
    const label = host.slice(0, -".localhost".length);
    if (!label.includes(".") && !RESERVED_SUBDOMAIN_LABELS.has(label)) {
      return publicResult("SUBDOMAIN", host, pathname);
    }
    return {
      hostClass: "APP",
      siteKey: null,
      redirectToAppHost: false,
      reservedInfrastructure: true,
    };
  }

  if (host === `app.${platform}`) {
    return appResult();
  }

  if (host.endsWith(`.${platform}`)) {
    const label = host.slice(0, -(platform.length + 1));
    if (!label.includes(".") && !RESERVED_SUBDOMAIN_LABELS.has(label)) {
      return publicResult("SUBDOMAIN", host, pathname);
    }
    return {
      hostClass: "APP",
      siteKey: null,
      redirectToAppHost: false,
      reservedInfrastructure: true,
    };
  }

  if (host === platform) {
    const slug = singleSegment(pathname);
    if (slug && !RESERVED_PATHS.has(slug) && !slug.includes(".")) {
      return publicResult("PATH", host, `/${slug}`);
    }
    return appResult(true);
  }

  if (host === `www.${platform}`) {
    return appResult(true);
  }

  const labels = host.split(".");
  if (host.startsWith("www.") || labels.length > 2) {
    return publicResult("CUSTOM", host, pathname);
  }

  return publicResult("APEX_REDIRECT", host, pathname);
}
