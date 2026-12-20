/**
 * Public portfolio fetch helper.
 * Strips Cookie and Authorization before any call (DOC-P6-01, DOC-P7-02).
 * The generated OpenAPI client is the only FastAPI wrapper.
 */

const STRIPPED_HEADERS = ["cookie", "authorization"] as const;

export function stripCredentialHeaders(headers: Headers): Headers {
  const next = new Headers(headers);
  for (const name of STRIPPED_HEADERS) {
    next.delete(name);
  }
  return next;
}

export function createPublicFetch(baseFetch: typeof fetch = fetch): typeof fetch {
  return async (input, init) => {
    const headers = stripCredentialHeaders(new Headers(init?.headers));
    return baseFetch(input, { ...init, headers, credentials: "omit" });
  };
}
