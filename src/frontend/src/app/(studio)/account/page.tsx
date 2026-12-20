"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

type SessionRow = { session_id: string; current: boolean; user_agent_summary: string | null };

export default function AccountPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [version, setVersion] = useState(1);
  const [sessions, setSessions] = useState<SessionRow[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void studioClient()
      .GET("/api/v1/users/me")
      .then((result) => {
        if (result.data && isMe(result.data)) {
          setFullName(result.data.user.full_name);
          setVersion(result.data.user.version);
        }
      });
    void studioClient()
      .GET("/api/v1/users/me/sessions")
      .then((result) => {
        if (result.data && isSessions(result.data)) {
          setSessions(result.data.items);
        }
      });
  }, []);

  async function saveName(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const result = await studioClient().PATCH("/api/v1/users/me", {
      headers: { "If-Match": `"v${version}"` },
      body: { full_name: fullName, version },
    });
    if (result.response.ok && isUser(result.data)) {
      setVersion(result.data.version);
      setMessage("Name saved.");
      setError(null);
      return;
    }
    setError(problemMessage(result.error));
  }

  async function signOut() {
    await studioClient().POST("/api/v1/auth/logout");
    router.push("/login");
  }

  return (
    <main id="main">
      <h1>Account</h1>
      <form onSubmit={saveName}>
        <label htmlFor="full_name">
          Full name
          <input id="full_name" value={fullName} onChange={(event) => setFullName(event.target.value)} required />
        </label>
        <button type="submit">Save name</button>
      </form>
      {message ? <p role="status">{message}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      <h2>Sessions</h2>
      <ul>
        {sessions.map((session) => (
          <li key={session.session_id}>
            {session.current ? "This browser" : "Other session"}
            {session.user_agent_summary ? ` · ${session.user_agent_summary}` : ""}
          </li>
        ))}
      </ul>
      <button type="button" onClick={() => void signOut()}>
        Sign out
      </button>
    </main>
  );
}

function isMe(value: unknown): value is { user: { full_name: string; version: number } } {
  return Boolean(value && typeof value === "object" && "user" in value);
}

function isUser(value: unknown): value is { version: number } {
  return Boolean(value && typeof value === "object" && "version" in value && typeof value.version === "number");
}

function isSessions(value: unknown): value is { items: SessionRow[] } {
  return Boolean(value && typeof value === "object" && "items" in value && Array.isArray(value.items));
}
