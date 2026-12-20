"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { studioClient } from "@/lib/browser-api";

export default function OAuthCallbackPage() {
  const params = useParams<{ provider: string }>();
  const [detail, setDetail] = useState("This sign-in provider is not available.");

  useEffect(() => {
    const provider = params.provider;
    if (!provider) {
      return;
    }
    void studioClient()
      .GET("/api/v1/auth/oauth/{provider}/authorize", {
        params: { path: { provider } },
      })
      .then((result) => {
        if (!result.response.ok) {
          setDetail("This sign-in provider is not available.");
        }
      })
      .catch(() => {
        setDetail("This sign-in provider is not available.");
      });
  }, [params.provider]);

  return (
    <main>
      <h1>Sign-in unavailable</h1>
      <p role="status">{detail}</p>
      <p>
        <Link href="/login">Back to sign in</Link>
      </p>
    </main>
  );
}
