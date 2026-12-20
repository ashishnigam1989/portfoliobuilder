"use client";

import createClient from "openapi-fetch";

import type { paths } from "./api-client/schema";

let csrfToken: string | null = null;

export function rememberCsrf(token: string | null) {
  csrfToken = token;
}

export function currentCsrfToken(): string | null {
  return csrfToken;
}

export function studioClient() {
  return createClient<paths>({
    baseUrl: "",
    credentials: "include",
    headers: csrfToken ? { "X-CSRF-Token": csrfToken } : {},
  });
}

export function problemMessage(error: unknown): string {
  if (error && typeof error === "object" && "detail" in error && typeof error.detail === "string") {
    return error.detail;
  }
  return "Something went wrong. Try again.";
}
