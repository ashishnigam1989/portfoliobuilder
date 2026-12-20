"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { studioClient } from "@/lib/browser-api";
import { PROFILE_SECTIONS } from "@/lib/profile-sections";

export default function ProfileRailPage() {
  const params = useParams<{ workspaceId: string }>();
  const [name, setName] = useState<string | null>(null);
  const [score, setScore] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/profile", {
        params: { path: { workspace_id: workspaceId } },
      })
      .then((result) => {
        if (result.response.ok && isProfile(result.data)) {
          setName(result.data.profile.full_name);
          return;
        }
        setError("This workspace was not found.");
      });
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/profile/completeness", {
        params: { path: { workspace_id: workspaceId } },
      })
      .then((result) => {
        if (result.response.ok && isScore(result.data)) {
          setScore(result.data.completeness_score);
        }
      });
  }, [params.workspaceId]);

  return (
    <main id="main">
      <h1>{name ? `${name}'s profile` : "Profile"}</h1>
      <p>Completeness is {score ?? 0} out of 100. The score counts sections you have filled.</p>
      {error ? <p role="alert">{error}</p> : null}
      <nav aria-label="Profile sections">
        <ul>
          {PROFILE_SECTIONS.map((section) => (
            <li key={section.slug}>
              <Link href={`/workspaces/${params.workspaceId}/profile/${section.slug}`}>
                {section.title}
              </Link>
            </li>
          ))}
          <li>
            <Link href={`/workspaces/${params.workspaceId}/profile/imports`}>Resume import</Link>
          </li>
          <li>
            <Link href={`/workspaces/${params.workspaceId}/media`}>Media library</Link>
          </li>
        </ul>
      </nav>
    </main>
  );
}

function isProfile(value: unknown): value is { profile: { full_name: string } } {
  return Boolean(
    value &&
      typeof value === "object" &&
      "profile" in value &&
      value.profile &&
      typeof value.profile === "object" &&
      "full_name" in value.profile,
  );
}

function isScore(value: unknown): value is { completeness_score: number } {
  return Boolean(
    value &&
      typeof value === "object" &&
      "completeness_score" in value &&
      typeof value.completeness_score === "number",
  );
}
