"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { problemMessage, rememberCsrf, studioClient } from "@/lib/browser-api";

const CAREER_STAGES = [
  "STUDENT",
  "FRESHER",
  "WORKING_PROFESSIONAL",
  "DEVELOPER",
  "DESIGNER",
  "FREELANCER",
  "CONSULTANT",
  "FOUNDER",
  "OTHER",
] as const;

export default function RegisterPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const stage = String(form.get("initial_career_stage") ?? "");
    setPending(true);
    setError(null);
    const result = await studioClient().POST("/api/v1/auth/register", {
      body: {
        email: String(form.get("email") ?? ""),
        password: String(form.get("password") ?? ""),
        full_name: String(form.get("full_name") ?? ""),
        initial_career_stage: stage ? (stage as (typeof CAREER_STAGES)[number]) : undefined,
      },
    });
    setPending(false);
    if (result.response.status === 201 && isRegistered(result.data)) {
      rememberCsrf(result.data.session.csrf_token);
      const workspaceId = result.data.default_workspace?.id;
      if (workspaceId) {
        router.push(`/workspaces/${workspaceId}/dashboard`);
        return;
      }
    }
    if (result.response.status === 202) {
      setError("Check your email to continue.");
      return;
    }
    setError(problemMessage(result.error));
  }

  return (
    <main>
      <h1>Create your account</h1>
      <p>This creates your personal workspace. OAuth sign-in is unavailable.</p>
      <form onSubmit={onSubmit}>
        <label htmlFor="full_name">
          Full name
          <input id="full_name" name="full_name" autoComplete="name" required />
        </label>
        <label htmlFor="email">
          Email
          <input id="email" name="email" type="email" autoComplete="email" required />
        </label>
        <label htmlFor="password">
          Password
          <input id="password" name="password" type="password" autoComplete="new-password" minLength={12} required />
        </label>
        <label htmlFor="initial_career_stage">
          Career stage
          <select id="initial_career_stage" name="initial_career_stage" defaultValue="FRESHER">
            {CAREER_STAGES.map((stage) => (
              <option key={stage} value={stage}>
                {stage.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" aria-busy={pending} disabled={pending}>
          Create account
        </button>
        {error ? <p role="alert">{error}</p> : null}
      </form>
      <p>
        <Link href="/login">Already have an account? Sign in</Link>
      </p>
    </main>
  );
}

function isRegistered(value: unknown): value is {
  session: { csrf_token: string };
  default_workspace?: { id: string } | null;
} {
  if (!value || typeof value !== "object" || !("session" in value)) {
    return false;
  }
  const session = value.session;
  return Boolean(session && typeof session === "object" && "csrf_token" in session);
}
