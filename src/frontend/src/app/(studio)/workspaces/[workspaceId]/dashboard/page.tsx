"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";

type Action = { section_key?: string; label?: string };
type PortfolioCard = {
  id?: string;
  title?: string;
  template_display_name?: string;
  semver?: string;
  visibility_mode?: string;
  primary_live_url?: string | null;
};

export default function WorkspaceDashboardPage() {
  const params = useParams<{ workspaceId: string }>();
  const [name, setName] = useState("Workspace");
  const [score, setScore] = useState<number | null>(null);
  const [actions, setActions] = useState<Action[]>([]);
  const [portfolios, setPortfolios] = useState<PortfolioCard[]>([]);
  const [resumes, setResumes] = useState(0);
  const [pending, setPending] = useState(0);
  const [comments, setComments] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const workspaceId = params.workspaceId;
    if (!workspaceId) {
      return;
    }
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/dashboard", {
        params: { path: { workspace_id: workspaceId } },
      })
      .then((result) => {
        if (!result.response.ok || !isRecord(result.data)) {
          setError(problemMessage(result.error));
          return;
        }
        const workspace = record(result.data.workspace);
        const profile = record(result.data.profile_summary);
        const portfolioSummary = record(result.data.portfolios_summary);
        const resumesSummary = record(result.data.resumes_summary);
        const ai = record(result.data.ai_activity_summary);
        setName(text(workspace?.display_name) || "Workspace");
        setScore(typeof profile?.completeness_score === "number" ? profile.completeness_score : 0);
        setActions(Array.isArray(profile?.next_recommended_actions) ? profile.next_recommended_actions : []);
        setPortfolios(Array.isArray(portfolioSummary?.items) ? portfolioSummary.items : []);
        setResumes(typeof resumesSummary?.total_count === "number" ? resumesSummary.total_count : 0);
        setPending(typeof ai?.pending_review_count === "number" ? ai.pending_review_count : 0);
        setComments(
          typeof result.data.open_review_comments_count === "number"
            ? result.data.open_review_comments_count
            : 0,
        );
      })
      .catch(() => setError("The dashboard could not be loaded."));
  }, [params.workspaceId]);

  return (
    <main id="main">
      <h1>{name}</h1>
      <p>Completeness is {score ?? 0} out of 100. The score counts sections you have filled.</p>
      {error ? <p role="alert">{error}</p> : null}
      <section aria-label="Next profile steps">
        <h2>Profile</h2>
        {actions.length === 0 ? <p>Profile sections you care about can be added when you have them.</p> : null}
        <ul>
          {actions.map((action) => (
            <li key={action.section_key}>
              <Link href={`/workspaces/${params.workspaceId}/profile/${sectionSlug(action.section_key)}`}>
                {action.label}
              </Link>
            </li>
          ))}
        </ul>
      </section>
      <section aria-label="Portfolios">
        <h2>Portfolios</h2>
        {portfolios.length === 0 ? (
          <p>
            No draft yet. <Link href={`/workspaces/${params.workspaceId}/portfolios/new`}>Create a portfolio</Link>
          </p>
        ) : (
          <ul>
            {portfolios.map((item) => (
              <li key={item.id}>
                <Link href={`/workspaces/${params.workspaceId}/portfolios/${item.id}`}>{item.title}</Link>
                <span>
                  {" "}
                  {item.template_display_name} {item.semver}. {item.visibility_mode}.{" "}
                  {item.primary_live_url ? item.primary_live_url : "No public URL yet."}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section aria-label="Resumes">
        <h2>Resumes</h2>
        <p>
          {resumes} resume drafts.{" "}
          <Link href={`/workspaces/${params.workspaceId}/resumes`}>Open resumes</Link>
        </p>
      </section>
      <section aria-label="Suggestions and comments">
        <h2>Waiting</h2>
        <p>{pending} suggestions waiting. Suggestion review is a later step.</p>
        <p>{comments} open comments. Commenting stays unavailable while reviewer roles are undecided.</p>
      </section>
    </main>
  );
}

function sectionSlug(key: string | undefined): string {
  if (key === "headline" || key === "summary") {
    return "identity";
  }
  if (key === "custom_sections") {
    return "custom-sections";
  }
  return (key ?? "identity").replaceAll("_", "-");
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}

function record(value: unknown): Record<string, unknown> | null {
  return isRecord(value) ? value : null;
}

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}
