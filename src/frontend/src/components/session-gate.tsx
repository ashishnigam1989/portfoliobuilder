"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { rememberCsrf, studioClient } from "@/lib/browser-api";
import { safeReturnPath } from "@/lib/return-to";

export function SessionGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const result = await studioClient().GET("/api/v1/auth/session");
        if (cancelled) {
          return;
        }
        if (result.response.status === 200 && result.data?.session.csrf_token) {
          rememberCsrf(result.data.session.csrf_token);
          setReady(true);
          return;
        }
      } catch {
        if (cancelled) {
          return;
        }
      }
      const target = safeReturnPath(pathname) ?? "/workspaces";
      router.replace(`/login?return=${encodeURIComponent(target)}`);
    })();
    return () => {
      cancelled = true;
    };
  }, [pathname, router]);

  if (!ready) {
    return (
      <main aria-busy="true">
        <h1>Checking your session</h1>
        <p>Signed-out visitors go to sign in.</p>
      </main>
    );
  }

  return (
    <>
      <a href="#main">Skip to content</a>
      {children}
    </>
  );
}
