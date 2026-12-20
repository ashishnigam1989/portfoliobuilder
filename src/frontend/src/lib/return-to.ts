const ALLOWED_PREFIXES = [
  "/workspaces",
  "/account",
  "/organizations",
  "/admin",
  "/support",
  "/onboarding",
];

/** Same-origin return path. Off-site and unknown prefixes are dropped. */
export function safeReturnPath(value: string | null | undefined): string | null {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.includes("\\")) {
    return null;
  }
  if (value.includes("://") || value.includes("%2f%2f") || value.includes("%2F%2F")) {
    return null;
  }
  const path = value.split("?")[0] ?? value;
  const allowed = ALLOWED_PREFIXES.some(
    (prefix) => path === prefix || path.startsWith(`${prefix}/`),
  );
  return allowed ? value : null;
}
