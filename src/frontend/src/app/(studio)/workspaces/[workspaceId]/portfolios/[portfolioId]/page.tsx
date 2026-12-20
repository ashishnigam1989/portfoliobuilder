"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { PublishPanel } from "@/components/publish-panel";
import { problemMessage, studioClient } from "@/lib/browser-api";
import { PREVIEW_FRAME_WIDTHS } from "@/lib/draft-studio";

type Section = {
  id: string;
  section_slot_key: string;
  is_visible: boolean;
  sort_order: number;
  display_title_override: string | null;
  layout_variant: string | null;
};

type Theme = {
  schema_version: 1;
  palette_preset_id: string;
  accent_hex: string | null;
  heading_font_id: string;
  body_font_id: string;
  density: "COMPACT" | "COMFORTABLE" | "SPACIOUS";
  color_mode: "LIGHT" | "DARK" | "SYSTEM";
};

type TemplateChoice = { template_id?: string; display_name?: string; slug?: string };

export default function PortfolioCanvasPage() {
  const params = useParams<{ workspaceId: string; portfolioId: string }>();
  const [title, setTitle] = useState("");
  const [version, setVersion] = useState(1);
  const [visibilityMode, setVisibilityMode] = useState("DRAFT_PRIVATE");
  const [templateName, setTemplateName] = useState("");
  const [sections, setSections] = useState<Section[]>([]);
  const [theme, setTheme] = useState<Theme | null>(null);
  const [headline, setHeadline] = useState("");
  const [templates, setTemplates] = useState<TemplateChoice[]>([]);
  const [targetTemplate, setTargetTemplate] = useState("");
  const [keepTokens, setKeepTokens] = useState(true);
  const [switchSummary, setSwitchSummary] = useState<string | null>(null);
  const [width, setWidth] = useState<(typeof PREVIEW_FRAME_WIDTHS)[number]>(1280);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  function applyDraft(data: unknown, ok: boolean, failure: unknown) {
    if (!ok || !isRecord(data) || !isRecord(data.portfolio)) {
      setError(problemMessage(failure));
      return;
    }
    const portfolio = data.portfolio;
    const template = isRecord(data.template) ? data.template : {};
    setTitle(text(portfolio.title));
    setVersion(typeof portfolio.version === "number" ? portfolio.version : 1);
    setVisibilityMode(text(portfolio.visibility_mode) || "DRAFT_PRIVATE");
    setTemplateName(`${text(template.display_name)} ${text(template.semver)}`);
    setSections(Array.isArray(data.sections) ? data.sections.filter(isSection) : []);
    const tokens = isRecord(portfolio.theme_tokens_jsonb) ? portfolio.theme_tokens_jsonb : null;
    if (tokens) {
      setTheme({
        schema_version: 1,
        palette_preset_id: text(tokens.palette_preset_id) || "slate-indigo",
        accent_hex: typeof tokens.accent_hex === "string" ? tokens.accent_hex : null,
        heading_font_id: text(tokens.heading_font_id) || "inter",
        body_font_id: text(tokens.body_font_id) || "inter",
        density: density(tokens.density),
        color_mode: mode(tokens.color_mode),
      });
    }
  }

  async function load() {
    const workspaceId = params.workspaceId;
    const portfolioId = params.portfolioId;
    if (!workspaceId || !portfolioId) {
      return;
    }
    const result = await studioClient().GET(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}",
      { params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } } },
    );
    applyDraft(result.data, result.response.ok, result.error);
  }

  useEffect(() => {
    const workspaceId = params.workspaceId;
    const portfolioId = params.portfolioId;
    if (!workspaceId || !portfolioId) {
      return;
    }
    let cancelled = false;
    void studioClient()
      .GET("/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}", {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
      })
      .then((result) => {
        if (!cancelled) {
          applyDraft(result.data, result.response.ok, result.error);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setError("This draft could not be loaded.");
        }
      });
    void studioClient()
      .GET("/api/v1/templates", { params: { query: { template_kind: "PORTFOLIO" } } })
      .then((result) => {
        if (cancelled || !result.response.ok || !isRecord(result.data) || !Array.isArray(result.data.items)) {
          return;
        }
        const items = result.data.items.filter(isRecord);
        setTemplates(items);
        const first = items[0]?.template_id;
        if (typeof first === "string") {
          setTargetTemplate(first);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [params.portfolioId, params.workspaceId]);

  async function saveSections(event: React.FormEvent) {
    event.preventDefault();
    const workspaceId = params.workspaceId;
    const portfolioId = params.portfolioId;
    if (!workspaceId || !portfolioId) {
      return;
    }
    const result = await studioClient().PUT(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/sections",
      {
        params: { path: { workspace_id: workspaceId, portfolio_id: portfolioId } },
        body: {
          version,
          sections: sections.map((section) => ({
            id: section.id,
            is_visible: section.is_visible,
            sort_order: section.sort_order,
            display_title_override: section.display_title_override,
            layout_variant: section.layout_variant,
          })),
        },
        headers: { "If-Match": `"v${version}"` },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage("Sections saved. Profile items were not deleted.");
    await load();
  }

  async function saveTheme(event: React.FormEvent) {
    event.preventDefault();
    if (!theme || !params.workspaceId || !params.portfolioId) {
      return;
    }
    const result = await studioClient().PATCH(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}",
      {
        params: { path: { workspace_id: params.workspaceId, portfolio_id: params.portfolioId } },
        body: { version, theme_tokens: theme },
        headers: { "If-Match": `"v${version}"` },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      setMessage(null);
      return;
    }
    setError(null);
    setMessage("Theme saved.");
    await load();
  }

  async function saveOverride(event: React.FormEvent) {
    event.preventDefault();
    if (!params.workspaceId || !params.portfolioId) {
      return;
    }
    const result = await studioClient().PUT(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides",
      {
        params: { path: { workspace_id: params.workspaceId, portfolio_id: params.portfolioId } },
        body: {
          target_entity_type: "PROFILE",
          field_key: "headline",
          override_payload: {
            schema_version: 1,
            value_kind: "PLAIN_TEXT",
            plain_text: headline,
            canonical_source_sha256: "0".repeat(64),
          },
        },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setMessage("Override saved on this draft. The profile headline was not changed.");
    setError(null);
  }

  async function switchTemplate(event: React.FormEvent) {
    event.preventDefault();
    if (!params.workspaceId || !params.portfolioId || !targetTemplate) {
      return;
    }
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/switch-template",
      {
        params: { path: { workspace_id: params.workspaceId, portfolio_id: params.portfolioId } },
        body: {
          version,
          target_template_id: targetTemplate,
          preserve_compatible_theme_tokens: keepTokens,
        },
        headers: { "If-Match": `"v${version}"` },
      },
    );
    if (!result.response.ok || !isRecord(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    const warnings = Array.isArray(result.data.unmapped_slot_warnings)
      ? result.data.unmapped_slot_warnings.filter(isRecord)
      : [];
    const warningText = warnings
      .map((row) => (typeof row.message === "string" ? row.message : ""))
      .filter(Boolean)
      .join(" ");
    setSwitchSummary(
      `Remapped ${String(result.data.remapped_section_count)} sections. Kept ${String(result.data.preserved_item_selections_count)} item selections and ${String(result.data.preserved_copy_overrides_count)} overrides. ${warningText}`,
    );
    setError(null);
    await load();
  }

  const previewSrc =
    params.workspaceId && params.portfolioId
      ? `/workspaces/${params.workspaceId}/portfolios/${params.portfolioId}/preview`
      : "";

  return (
    <main id="main" className="studio-wide">
      <h1>{title || "Draft portfolio"}</h1>
      <p>
        Template {templateName}. Draft preview.
        {visibilityMode === "PUBLISHED_PUBLIC"
          ? " Live version is public. Further edits stay in draft until you republish."
          : " Nothing is public until you publish."}
      </p>
      {error ? <p role="alert">{error}</p> : null}
      {message ? <p role="status">{message}</p> : null}
      <div>
        {PREVIEW_FRAME_WIDTHS.map((frame) => (
          <button key={frame} type="button" aria-pressed={width === frame} onClick={() => setWidth(frame)}>
            {frame}
          </button>
        ))}
      </div>
      <iframe className="preview-frame" title="Draft preview" src={previewSrc} style={{ width }} />
      <form onSubmit={(event) => void saveSections(event)}>
        <fieldset>
          <legend>Sections</legend>
          {sections.map((section, index) => (
            <label key={section.id}>
              <input
                type="checkbox"
                checked={section.is_visible}
                onChange={(event) => {
                  const next = sections.slice();
                  next[index] = { ...section, is_visible: event.target.checked };
                  setSections(next);
                }}
              />
              {section.section_slot_key}
            </label>
          ))}
        </fieldset>
        <button type="submit">Save sections</button>
      </form>
      {theme ? (
        <form onSubmit={(event) => void saveTheme(event)}>
          <fieldset>
            <legend>Theme</legend>
            <label>
              Palette
              <select
                value={theme.palette_preset_id}
                onChange={(event) => setTheme({ ...theme, palette_preset_id: event.target.value })}
              >
                <option value="slate-indigo">slate-indigo</option>
                <option value="zinc-emerald">zinc-emerald</option>
                <option value="stone-amber">stone-amber</option>
              </select>
            </label>
            <label>
              Accent
              <input
                value={theme.accent_hex ?? ""}
                onChange={(event) => setTheme({ ...theme, accent_hex: event.target.value || null })}
              />
            </label>
            <label>
              Heading font
              <select
                value={theme.heading_font_id}
                onChange={(event) => setTheme({ ...theme, heading_font_id: event.target.value })}
              >
                <option value="inter">inter</option>
                <option value="jetbrains-mono">jetbrains-mono</option>
                <option value="fraunces">fraunces</option>
              </select>
            </label>
            <label>
              Density
              <select
                value={theme.density}
                onChange={(event) => setTheme({ ...theme, density: density(event.target.value) })}
              >
                <option value="COMPACT">Compact</option>
                <option value="COMFORTABLE">Comfortable</option>
                <option value="SPACIOUS">Spacious</option>
              </select>
            </label>
          </fieldset>
          <button type="submit">Save theme</button>
        </form>
      ) : null}
      <form onSubmit={(event) => void saveOverride(event)}>
        <label>
          Draft headline override
          <input value={headline} onChange={(event) => setHeadline(event.target.value)} maxLength={400} />
        </label>
        <button type="submit">Save override</button>
      </form>
      <form onSubmit={(event) => void switchTemplate(event)}>
        <fieldset>
          <legend>Change template</legend>
          <p>
            Your profile, selected items, SEO, and compatible text overrides stay. The live site stays
            on the current published version until you republish.
          </p>
          <label>
            Template
            <select value={targetTemplate} onChange={(event) => setTargetTemplate(event.target.value)}>
              {templates.map((item) => (
                <option key={text(item.template_id)} value={text(item.template_id)}>
                  {text(item.display_name)}
                </option>
              ))}
            </select>
          </label>
          <label>
            <input
              type="checkbox"
              checked={keepTokens}
              onChange={(event) => setKeepTokens(event.target.checked)}
            />
            Keep compatible colors and fonts
          </label>
        </fieldset>
        <button type="submit">Switch template</button>
      </form>
      {switchSummary ? <p role="status">{switchSummary}</p> : null}
      {params.workspaceId && params.portfolioId ? (
        <PublishPanel
          workspaceId={params.workspaceId}
          portfolioId={params.portfolioId}
          version={version}
          visibilityMode={visibilityMode}
          onChanged={load}
        />
      ) : null}
    </main>
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}

function isSection(value: unknown): value is Section {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.section_slot_key === "string" &&
    typeof value.is_visible === "boolean"
  );
}

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

function density(value: unknown): Theme["density"] {
  if (value === "COMPACT" || value === "SPACIOUS" || value === "COMFORTABLE") {
    return value;
  }
  return "COMFORTABLE";
}

function mode(value: unknown): Theme["color_mode"] {
  if (value === "LIGHT" || value === "DARK" || value === "SYSTEM") {
    return value;
  }
  return "SYSTEM";
}
