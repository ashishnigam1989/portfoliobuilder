"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

function ConfirmForm() {
  const params = useSearchParams();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const result = await studioClient().POST("/api/v1/auth/password-reset/confirm", {
      body: {
        token: String(form.get("token") ?? ""),
        password: String(form.get("password") ?? ""),
      },
    });
    if (result.response.ok) {
      router.push("/login");
      return;
    }
    setError(problemMessage(result.error));
  }

  return (
    <main>
      <h1>Choose a new password</h1>
      <form onSubmit={onSubmit}>
        <label htmlFor="token">
          Reset token
          <input id="token" name="token" defaultValue={params.get("token") ?? ""} required />
        </label>
        <label htmlFor="password">
          New password
          <input id="password" name="password" type="password" autoComplete="new-password" minLength={12} required />
        </label>
        <button type="submit">Update password</button>
        {error ? <p role="alert">{error}</p> : null}
      </form>
    </main>
  );
}

export default function PasswordResetConfirmPage() {
  return (
    <Suspense fallback={<main><h1>Choose a new password</h1></main>}>
      <ConfirmForm />
    </Suspense>
  );
}
