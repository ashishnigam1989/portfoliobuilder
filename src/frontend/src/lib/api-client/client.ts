/**
 * Studio client. Session cookie forwarding and the CSRF header live here.
 * The CSRF token is held by the caller in tab memory. This module does not
 * persist it. Auth screens arrive in M1.
 */

import createClient from "openapi-fetch";

import type { paths } from "./schema";
import { createPublicFetch } from "./public-client";

export const SESSION_COOKIE_NAME = "__Host-pb_session";
export const CSRF_HEADER_NAME = "X-CSRF-Token";

export function studioHeaders(sessionToken: string, csrfToken: string): Headers {
  const headers = new Headers();
  headers.set("cookie", `${SESSION_COOKIE_NAME}=${sessionToken}`);
  headers.set(CSRF_HEADER_NAME, csrfToken);
  return headers;
}

export function createStudioClient(baseUrl: string, sessionToken: string, csrfToken: string) {
  return createClient<paths>({
    baseUrl,
    headers: studioHeaders(sessionToken, csrfToken),
  });
}

export function createPublicClient(baseUrl: string) {
  return createClient<paths>({
    baseUrl,
    fetch: createPublicFetch(),
  });
}
