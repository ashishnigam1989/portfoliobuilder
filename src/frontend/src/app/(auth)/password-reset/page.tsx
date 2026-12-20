"use client";

import { FormEvent, useState } from "react";

import { studioClient } from "@/lib/browser-api";

export default function PasswordResetPage() {
  const [sent, setSent] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await studioClient().POST("/api/v1/auth/password-reset/request", {
      body: { email: String(form.get("email") ?? "") },
    });
    setSent(true);
  }

  return (
    <main>
      <h1>Reset password</h1>
      <form onSubmit={onSubmit}>
        <label htmlFor="email">
          Email
          <input id="email" name="email" type="email" autoComplete="email" required />
        </label>
        <button type="submit">Send reset email</button>
      </form>
      {sent ? <p role="status">Check your email to continue.</p> : null}
    </main>
  );
}
