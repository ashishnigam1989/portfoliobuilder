"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";
import { SECTION_HINTS } from "@/lib/profile-sections";

const STAGES = [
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

export default function OnboardingPage() {
  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const [version, setVersion] = useState(1);
  const [step, setStep] = useState(1);
  const [stage, setStage] = useState<(typeof STAGES)[number]>("STUDENT");
  const [fullName, setFullName] = useState("");
  const [headline, setHeadline] = useState("");
  const [summary, setSummary] = useState("");
  const [institution, setInstitution] = useState("");
  const [credential, setCredential] = useState("");
  const [score, setScore] = useState<number | null>(null);
  const [hints, setHints] = useState<string[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void studioClient()
      .GET("/api/v1/workspaces")
      .then(async (listed) => {
        const id = firstWorkspaceId(listed.data);
        if (!id) {
          setError("No workspace was found.");
          return;
        }
        setWorkspaceId(id);
        const profile = await studioClient().GET("/api/v1/workspaces/{workspace_id}/profile", {
          params: { path: { workspace_id: id } },
        });
        if (isProfile(profile.data)) {
          setVersion(profile.data.profile.version);
          setFullName(profile.data.profile.full_name);
          if (profile.data.profile.career_stage) {
            setStage(profile.data.profile.career_stage);
          }
        }
      });
  }, []);

  async function saveStage(next: (typeof STAGES)[number]) {
    if (!workspaceId) {
      return;
    }
    setStage(next);
    setError(null);
    const result = await studioClient().PATCH("/api/v1/workspaces/{workspace_id}/profile", {
      params: { path: { workspace_id: workspaceId } },
      headers: { "If-Match": `"v${version}"` },
      body: { career_stage: next, version },
    });
    if (result.response.ok && isRoot(result.data)) {
      setVersion(result.data.version);
      setMessage("Career stage saved.");
      return;
    }
    setError(problemMessage(result.error));
  }

  async function saveBasics(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!workspaceId) {
      return;
    }
    setError(null);
    const current = await studioClient().GET("/api/v1/workspaces/{workspace_id}/profile", {
      params: { path: { workspace_id: workspaceId } },
    });
    const nextVersion = isProfile(current.data) ? current.data.profile.version : version;
    const result = await studioClient().PATCH("/api/v1/workspaces/{workspace_id}/profile", {
      params: { path: { workspace_id: workspaceId } },
      headers: { "If-Match": `"v${nextVersion}"` },
      body: {
        full_name: fullName,
        headline: headline || null,
        summary_ast: summary
          ? {
              schema_version: 1,
              type: "doc",
              content: [{ type: "paragraph", content: [{ type: "text", text: summary }] }],
            }
          : undefined,
        version: nextVersion,
      },
    });
    if (!result.response.ok || !isRoot(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    setVersion(result.data.version);
    if (institution && credential) {
      const education = await studioClient().POST(
        "/api/v1/workspaces/{workspace_id}/profile/educations",
        {
          params: { path: { workspace_id: workspaceId } },
          body: { institution_name: institution, credential_type: credential, is_current: false },
        },
      );
      if (!education.response.ok) {
        setError(problemMessage(education.error));
        return;
      }
    }
    setMessage("Basics saved. Nothing was invented for you.");
    setStep(3);
  }

  async function loadChecklist() {
    if (!workspaceId) {
      return;
    }
    const result = await studioClient().GET(
      "/api/v1/workspaces/{workspace_id}/profile/completeness",
      { params: { path: { workspace_id: workspaceId } } },
    );
    if (result.response.ok && isCompleteness(result.data)) {
      setScore(result.data.completeness_score);
      setHints(result.data.hints);
    }
    setStep(4);
  }

  return (
    <main id="main">
      <h1>Set up your profile</h1>
      <p>Step {step} of 4. You can skip any step. Import stays off until that product question is decided.</p>
      {step === 1 ? (
        <section>
          <h2>Career context</h2>
          <div role="group" aria-label="Career stage">
            {STAGES.map((item) => (
              <button key={item} type="button" aria-pressed={stage === item} onClick={() => void saveStage(item)}>
                {item.replaceAll("_", " ")}
              </button>
            ))}
          </div>
          <button type="button" onClick={() => setStep(2)}>
            Continue
          </button>
        </section>
      ) : null}
      {step === 2 ? (
        <form onSubmit={saveBasics}>
          <h2>Basics</h2>
          <label htmlFor="full_name">
            Full name
            <input id="full_name" value={fullName} onChange={(event) => setFullName(event.target.value)} required />
          </label>
          <label htmlFor="headline">
            Headline
            <input id="headline" value={headline} onChange={(event) => setHeadline(event.target.value)} />
          </label>
          <label htmlFor="summary">
            Summary
            <textarea id="summary" value={summary} onChange={(event) => setSummary(event.target.value)} />
          </label>
          <label htmlFor="institution">
            Education institution (optional)
            <input id="institution" value={institution} onChange={(event) => setInstitution(event.target.value)} />
          </label>
          <label htmlFor="credential">
            Credential (optional)
            <input id="credential" value={credential} onChange={(event) => setCredential(event.target.value)} />
          </label>
          <button type="submit">Save basics</button>
          <button type="button" onClick={() => setStep(3)}>
            Skip
          </button>
        </form>
      ) : null}
      {step === 3 ? (
        <section>
          <h2>Public handle</h2>
          <p>A public handle is chosen when you publish. Publishing is not part of this step.</p>
          <button type="button" onClick={() => void loadChecklist()}>
            See checklist
          </button>
        </section>
      ) : null}
      {step === 4 ? (
        <section>
          <h2>Checklist</h2>
          <p>Completeness is {score ?? 0} out of 100, based only on sections you already filled.</p>
          <ul>
            {(hints.length ? hints : Object.values(SECTION_HINTS)).map((hint) => (
              <li key={hint}>{hint}</li>
            ))}
          </ul>
          {workspaceId ? (
            <Link href={`/workspaces/${workspaceId}/profile`}>Open profile</Link>
          ) : null}
        </section>
      ) : null}
      {message ? <p role="status">{message}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
    </main>
  );
}

function firstWorkspaceId(value: unknown): string | null {
  if (!value || typeof value !== "object" || !("items" in value) || !Array.isArray(value.items)) {
    return null;
  }
  const first = value.items[0];
  if (!first || typeof first !== "object" || !("id" in first) || typeof first.id !== "string") {
    return null;
  }
  return first.id;
}

function isProfile(value: unknown): value is {
  profile: { version: number; full_name: string; career_stage?: (typeof STAGES)[number] | null };
} {
  if (!value || typeof value !== "object" || !("profile" in value)) {
    return false;
  }
  const profile = value.profile;
  return Boolean(
    profile &&
      typeof profile === "object" &&
      "version" in profile &&
      typeof profile.version === "number" &&
      "full_name" in profile &&
      typeof profile.full_name === "string",
  );
}

function isRoot(value: unknown): value is { version: number } {
  return Boolean(value && typeof value === "object" && "version" in value && typeof value.version === "number");
}

function isCompleteness(value: unknown): value is { completeness_score: number; hints: string[] } {
  if (!value || typeof value !== "object" || !("completeness_score" in value)) {
    return false;
  }
  const breakdown =
    "completeness_breakdown_jsonb" in value ? value.completeness_breakdown_jsonb : null;
  const hints: string[] = [];
  if (breakdown && typeof breakdown === "object" && "sections" in breakdown && Array.isArray(breakdown.sections)) {
    for (const section of breakdown.sections) {
      if (section && typeof section === "object" && "hint" in section && typeof section.hint === "string") {
        hints.push(section.hint);
      }
    }
  }
  Object.assign(value, { hints });
  return typeof value.completeness_score === "number";
}
