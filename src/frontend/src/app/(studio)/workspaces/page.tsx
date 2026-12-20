"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { studioClient } from "@/lib/browser-api";

type WorkspaceItem = {
  id: string;
  display_name: string;
  slug: string;
  role: string;
};

export default function WorkspacesPage() {
  const [items, setItems] = useState<WorkspaceItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void studioClient()
      .GET("/api/v1/workspaces")
      .then((result) => {
        if (!result.data || !isList(result.data)) {
          setError("Workspaces could not be loaded.");
          return;
        }
        setItems(result.data.items);
      })
      .catch(() => setError("Workspaces could not be loaded."));
  }, []);

  return (
    <main id="main">
      <h1>Workspaces</h1>
      <nav aria-label="Account">
        <Link href="/account">Account</Link>
      </nav>
      {error ? <p role="alert">{error}</p> : null}
      {items.length === 0 && !error ? <p>No workspaces yet.</p> : null}
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            <Link href={`/workspaces/${item.id}/dashboard`}>{item.display_name}</Link>
            <span> {item.role}</span>
          </li>
        ))}
      </ul>
    </main>
  );
}

function isList(value: unknown): value is { items: WorkspaceItem[] } {
  if (!value || typeof value !== "object" || !("items" in value)) {
    return false;
  }
  return Array.isArray(value.items);
}
