"use client";

import { useEffect, useState } from "react";

import { SuggestionReview } from "@/components/suggestion-review";
import {
  TONE_PRESETS,
  type SuggestionView,
  type TonePreset,
  canImprove,
  isSuggestion,
  plainFromDoc,
} from "@/lib/ai-review";
import { problemMessage, studioClient } from "@/lib/browser-api";

type Highlight = { id: string; highlight_text: string };
type Experience = {
  id: string;
  role_title?: string;
  highlights?: Highlight[];
};
type Project = { id: string; title?: string; summary_ast?: unknown };

export function SectionSuggestions({
  workspaceId,
  section,
}: {
  workspaceId: string;
  section: string;
}) {
  const [profileId, setProfileId] = useState("");
  const [experiences, setExperiences] = useState<Experience[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [tone, setTone] = useState<TonePreset>("PROFESSIONAL");
  const [suggestion, setSuggestion] = useState<SuggestionView | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (section !== "experiences" && section !== "projects") {
      return;
    }
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/profile", {
        params: { path: { workspace_id: workspaceId } },
      })
      .then((result) => {
        if (!result.response.ok || !isAggregate(result.data)) {
          return;
        }
        setProfileId(result.data.profile.id);
        setExperiences(result.data.experiences ?? []);
        setProjects(result.data.projects ?? []);
      });
  }, [section, workspaceId]);

  if (section !== "experiences" && section !== "projects") {
    return null;
  }

  async function improve(body: {
    capability_key: "AI_POLISH_EXPERIENCE_BULLETS" | "AI_POLISH_PROJECT_DESCRIPTION";
    target_entity_type: "EXPERIENCE" | "PROJECT";
    target_entity_id: string;
    target_field_key: "highlights" | "description";
  }) {
    const result = await studioClient().POST("/api/v1/workspaces/{workspace_id}/ai/suggestions", {
      params: { path: { workspace_id: workspaceId } },
      headers: { "Idempotency-Key": crypto.randomUUID() },
      body: {
        ...body,
        target_domain: "PROFILE",
        target_parent_id: profileId,
        tone_preset: tone,
        execution_mode: "SYNC_WITH_FALLBACK",
      },
    });
    if (result.response.ok && isSuggestion(result.data)) {
      setSuggestion(result.data);
      setError(null);
      return;
    }
    setError(problemMessage(result.error));
  }

  return (
    <section aria-label="Improve with AI">
      <h2>Improve with AI</h2>
      <label htmlFor={`${section}-tone`}>
        Tone
        <select
          id={`${section}-tone`}
          value={tone}
          onChange={(event) => setTone(event.target.value as TonePreset)}
        >
          {TONE_PRESETS.map((preset) => (
            <option key={preset} value={preset}>
              {preset}
            </option>
          ))}
        </select>
      </label>
      {section === "experiences"
        ? experiences.map((item) => {
            const text = (item.highlights ?? []).map((highlight) => highlight.highlight_text).join("\n");
            return (
              <p key={item.id}>
                {item.role_title ?? "Experience"}{" "}
                <button
                  type="button"
                  disabled={!canImprove(text)}
                  onClick={() =>
                    void improve({
                      capability_key: "AI_POLISH_EXPERIENCE_BULLETS",
                      target_entity_type: "EXPERIENCE",
                      target_entity_id: item.id,
                      target_field_key: "highlights",
                    })
                  }
                >
                  Improve bullets
                </button>
                {!canImprove(text) ? <span> Add at least 15 characters of notes first.</span> : null}
              </p>
            );
          })
        : projects.map((item) => {
            const text = plainFromDoc(item.summary_ast);
            return (
              <p key={item.id}>
                {item.title ?? "Project"}{" "}
                <button
                  type="button"
                  disabled={!canImprove(text)}
                  onClick={() =>
                    void improve({
                      capability_key: "AI_POLISH_PROJECT_DESCRIPTION",
                      target_entity_type: "PROJECT",
                      target_entity_id: item.id,
                      target_field_key: "description",
                    })
                  }
                >
                  Improve description
                </button>
                {!canImprove(text) ? <span> Add at least 15 characters of notes first.</span> : null}
              </p>
            );
          })}
      {message ? <p role="status">{message}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {suggestion ? (
        <SuggestionReview
          workspaceId={workspaceId}
          suggestion={suggestion}
          onClose={() => setSuggestion(null)}
          onDecided={(status) => {
            setMessage(status);
          }}
        />
      ) : null}
    </section>
  );
}

function isAggregate(value: unknown): value is {
  profile: { id: string };
  experiences?: Experience[];
  projects?: Project[];
} {
  return Boolean(
    value &&
      typeof value === "object" &&
      "profile" in value &&
      value.profile &&
      typeof value.profile === "object" &&
      "id" in value.profile,
  );
}
