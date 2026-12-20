"use client";

import { useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

function VerifyForm() {
  const params = useSearchParams();
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const result = await studioClient().POST("/api/v1/auth/email-verification/confirm", {
      body: { token: String(form.get("token") ?? "") },
    });
    if (result.response.ok) {
      setError(null);
      setMessage("Email verified.");
      return;
    }
    setMessage(null);
    setError(problemMessage(result.error));
  }

  return (
    <main>
      <h1>Verify email</h1>
      <form onSubmit={onSubmit}>
        <label htmlFor="token">
          Verification token
          <input id="token" name="token" defaultValue={params.get("token") ?? ""} required />
        </label>
        <button type="submit">Confirm email</button>
        {message ? <p role="status">{message}</p> : null}
        {error ? <p role="alert">{error}</p> : null}
      </form>
    </main>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<main><h1>Verify email</h1></main>}>
      <VerifyForm />
    </Suspense>
  );
}
