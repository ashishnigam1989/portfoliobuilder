"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";

import { problemMessage, rememberCsrf, studioClient } from "@/lib/browser-api";
import { safeReturnPath } from "@/lib/return-to";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const returnTo = safeReturnPath(params.get("return"));
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError(null);
    const result = await studioClient().POST("/api/v1/auth/login", {
      body: {
        email: String(form.get("email") ?? ""),
        password: String(form.get("password") ?? ""),
      },
    });
    setPending(false);
    if (result.response.ok && isSession(result.data)) {
      rememberCsrf(result.data.session.csrf_token);
      const workspaceId = result.data.default_workspace?.id ?? result.data.workspaces?.[0]?.id;
      router.push(returnTo ?? (workspaceId ? `/workspaces/${workspaceId}/dashboard` : "/workspaces"));
      return;
    }
    setError(problemMessage(result.error));
  }

  return (
    <main>
      <h1>Sign in</h1>
      <p>OAuth providers are unavailable until a provider is enabled.</p>
      <form onSubmit={onSubmit}>
        <label htmlFor="email">
          Email
          <input id="email" name="email" type="email" autoComplete="username" required />
        </label>
        <label htmlFor="password">
          Password
          <input id="password" name="password" type="password" autoComplete="current-password" required />
        </label>
        <button type="submit" aria-busy={pending} disabled={pending}>
          Sign in
        </button>
        {error ? (
          <p role="alert">{error}</p>
        ) : null}
      </form>
      <p>
        <Link href="/register">Create an account</Link>
      </p>
      <p>
        <Link href="/password-reset">Forgot password</Link>
      </p>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<main><h1>Sign in</h1></main>}>
      <LoginForm />
    </Suspense>
  );
}

function isSession(value: unknown): value is {
  session: { csrf_token: string };
  default_workspace?: { id: string } | null;
  workspaces?: { id: string }[];
} {
  if (!value || typeof value !== "object" || !("session" in value)) {
    return false;
  }
  const session = value.session;
  return Boolean(session && typeof session === "object" && "csrf_token" in session);
}
