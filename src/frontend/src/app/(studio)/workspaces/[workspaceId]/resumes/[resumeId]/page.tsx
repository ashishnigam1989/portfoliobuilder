"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { problemMessage, studioClient } from "@/lib/browser-api";
import { RESUME_LAYOUT_NOTE, exportControl } from "@/lib/resume-studio";

type Section = {
  id: string;
  section_slot_key: string;
  is_visible: boolean;
  sort_order: number;
  display_heading_override: string | null;
};

type Highlight = { id: string; text: string };
type ProfileItem = { id: string; label: string; entity_type: string; highlights: Highlight[] };
type Selection = {
  section_config_id: string;
  source_entity_id: string;
  source_entity_type: string;
  is_visible: boolean;
  selected_highlight_ids_jsonb?: { highlight_ids?: string[] };
};
type VersionRow = {
  id: string;
  version_label: string;
  version_number: number;
  semver?: string;
  created_at?: string;
};
type TemplateChoice = { template_id?: string; display_name?: string; slug?: string };

export default function ResumeCanvasPage() {
  const params = useParams<{ workspaceId: string; resumeId: string }>();
  const [title, setTitle] = useState("");
  const [role, setRole] = useState("");
  const [version, setVersion] = useState(1);
  const [savedVersions, setSavedVersions] = useState(0);
  const [sections, setSections] = useState<Section[]>([]);
  const [selections, setSelections] = useState<Selection[]>([]);
  const [catalog, setCatalog] = useState<Record<string, ProfileItem[]>>({});
  const [previewText, setPreviewText] = useState("");
  const [layouts, setLayouts] = useState<TemplateChoice[]>([]);
  const [targetLayout, setTargetLayout] = useState("");
  const [versions, setVersions] = useState<VersionRow[]>([]);
  const [versionLabel, setVersionLabel] = useState("");
  const [openSnapshot, setOpenSnapshot] = useState("");
  const [exportMessage, setExportMessage] = useState("");
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);
  const exportAction = exportControl(savedVersions);

  useEffect(() => {
    function warn(event: BeforeUnloadEvent) {
      if (!dirty) {
        return;
      }
      event.preventDefault();
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  useEffect(() => {
    void refresh().catch(() => setError("The resume could not be loaded."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.workspaceId, params.resumeId]);

  async function refresh() {
    const workspaceId = params.workspaceId;
    const resumeId = params.resumeId;
    if (!workspaceId || !resumeId) {
      return;
    }
    const client = studioClient();
    const [draft, preview, history, templates] = await Promise.all([
      client.GET("/api/v1/workspaces/{workspace_id}/resumes/{resume_id}", {
        params: { path: { workspace_id: workspaceId, resume_id: resumeId } },
      }),
      client.GET("/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/preview", {
        params: { path: { workspace_id: workspaceId, resume_id: resumeId } },
      }),
      client.GET("/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions", {
        params: { path: { workspace_id: workspaceId, resume_id: resumeId } },
      }),
      client.GET("/api/v1/templates", { params: { query: { template_kind: "RESUME" } } }),
    ]);
    if (!draft.response.ok || !isRecord(draft.data) || !isRecord(draft.data.resume)) {
      setError(problemMessage(draft.error));
      return;
    }
    const resume = draft.data.resume;
    setTitle(text(resume.title));
    setRole(text(resume.target_role_title));
    setVersion(typeof resume.version === "number" ? resume.version : 1);
    setSavedVersions(typeof resume.latest_version_number === "number" ? resume.latest_version_number : 0);
    setSections(Array.isArray(draft.data.sections) ? draft.data.sections.filter(isSection) : []);
    setSelections(Array.isArray(draft.data.item_selections) ? draft.data.item_selections.filter(isSelection) : []);
    setCatalog(isRecord(draft.data.profile_items) ? catalogFrom(draft.data.profile_items) : {});
    setPreviewText(preview.response.ok ? previewLines(preview.data) : "");
    setVersions(history.response.ok && isRecord(history.data) && Array.isArray(history.data.items) ? history.data.items.filter(isVersion) : []);
    const templateItems = templates.response.ok && isRecord(templates.data) && Array.isArray(templates.data.items)
      ? templates.data.items.filter(isTemplate)
      : [];
    setLayouts(templateItems);
    setTargetLayout((current) => current || text(templateItems[0]?.template_id));
    setDirty(false);
    setError(null);
  }

  async function saveSections() {
    const workspaceId = params.workspaceId;
    const resumeId = params.resumeId;
    if (!workspaceId || !resumeId) {
      return;
    }
    const result = await studioClient().PUT(
      "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/sections",
      {
        params: { path: { workspace_id: workspaceId, resume_id: resumeId } },
        headers: { "If-Match": `"v${version}"` },
        body: {
          version,
          sections: sections.map((section, index) => ({
            id: section.id,
            is_visible: section.is_visible,
            sort_order: index,
            display_heading_override: section.display_heading_override,
          })),
        },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    await refresh();
  }

  async function saveItems(section: Section) {
    const workspaceId = params.workspaceId;
    const resumeId = params.resumeId;
    if (!workspaceId || !resumeId) {
      return;
    }
    const items = selections
      .filter((row) => row.section_config_id === section.id && row.is_visible)
      .map((row, index) => ({
        source_entity_type: row.source_entity_type,
        source_entity_id: row.source_entity_id,
        is_visible: true,
        sort_order: index,
        selected_highlight_ids: row.selected_highlight_ids_jsonb?.highlight_ids ?? [],
      }));
    const result = await studioClient().PUT(
      "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/sections/{section_config_id}/items",
      {
        params: {
          path: { workspace_id: workspaceId, resume_id: resumeId, section_config_id: section.id },
        },
        body: { items },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    await refresh();
  }

  async function switchLayout() {
    const workspaceId = params.workspaceId;
    const resumeId = params.resumeId;
    if (!workspaceId || !resumeId || !targetLayout) {
      return;
    }
    if (!window.confirm("Change layout? Selected items stay saved.")) {
      return;
    }
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/switch-layout",
      {
        params: { path: { workspace_id: workspaceId, resume_id: resumeId } },
        headers: { "If-Match": `"v${version}"` },
        body: { version, target_template_id: targetLayout },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    const kept = isRecord(result.data) ? result.data.preserved_item_selections_count : 0;
    setExportMessage(`Layout updated. ${kept} selected items stayed.`);
    await refresh();
  }

  async function saveVersion(event: React.FormEvent) {
    event.preventDefault();
    const workspaceId = params.workspaceId;
    const resumeId = params.resumeId;
    if (!workspaceId || !resumeId || !versionLabel.trim()) {
      return;
    }
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions",
      {
        params: { path: { workspace_id: workspaceId, resume_id: resumeId } },
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: { version_label: versionLabel.trim(), auto_enqueue_export_formats: [] },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    setVersionLabel("");
    await refresh();
  }

  async function openVersion(versionId: string) {
    const workspaceId = params.workspaceId;
    const resumeId = params.resumeId;
    if (!workspaceId || !resumeId) {
      return;
    }
    const result = await studioClient().GET(
      "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}",
      {
        params: { path: { workspace_id: workspaceId, resume_id: resumeId, version_id: versionId } },
      },
    );
    if (!result.response.ok || !isRecord(result.data)) {
      setError(problemMessage(result.error));
      return;
    }
    setOpenSnapshot(previewLines(result.data.snapshot));
  }

  async function restoreVersion(versionId: string) {
    const workspaceId = params.workspaceId;
    const resumeId = params.resumeId;
    if (!workspaceId || !resumeId) {
      return;
    }
    if (
      !window.confirm(
        "Replace the current draft configuration with this version. Saved versions stay in history.",
      )
    ) {
      return;
    }
    const result = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/restore-to-draft",
      {
        params: { path: { workspace_id: workspaceId, resume_id: resumeId, version_id: versionId } },
        headers: { "If-Match": `"v${version}"` },
      },
    );
    if (!result.response.ok) {
      setError(problemMessage(result.error));
      return;
    }
    await refresh();
  }

  async function exportPdf() {
    const workspaceId = params.workspaceId;
    const resumeId = params.resumeId;
    const saved = versions[0];
    if (!workspaceId || !resumeId || !saved) {
      return;
    }
    setDownloadUrl(null);
    setExportMessage("Preparing PDF");
    const created = await studioClient().POST(
      "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports",
      {
        params: {
          path: { workspace_id: workspaceId, resume_id: resumeId, version_id: saved.id },
        },
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: { export_format: "PDF" },
      },
    );
    if (!created.response.ok || !isRecord(created.data) || typeof created.data.id !== "string") {
      setExportMessage(problemMessage(created.error));
      return;
    }
    const exportId = created.data.id;
    for (let attempt = 0; attempt < 8; attempt += 1) {
      const status = await studioClient().GET(
        "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}",
        {
          params: {
            path: {
              workspace_id: workspaceId,
              resume_id: resumeId,
              version_id: saved.id,
              export_id: exportId,
            },
          },
        },
      );
      const state = isRecord(status.data) ? status.data.status : "";
      if (state === "READY") {
        const download = await studioClient().GET(
          "/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}/download",
          {
            params: {
              path: {
                workspace_id: workspaceId,
                resume_id: resumeId,
                version_id: saved.id,
                export_id: exportId,
              },
            },
          },
        );
        const url = isRecord(download.data) ? download.data.download_url : null;
        setDownloadUrl(typeof url === "string" ? url : null);
        setExportMessage("PDF ready");
        return;
      }
      if (state === "FAILED") {
        setExportMessage("The PDF could not be prepared.");
        return;
      }
      await new Promise((resolve) => window.setTimeout(resolve, 400));
    }
    setExportMessage("Preparing PDF");
  }

  function toggleItem(section: Section, item: ProfileItem) {
    setDirty(true);
    setSelections((current) => {
      const existing = current.find(
        (row) => row.section_config_id === section.id && row.source_entity_id === item.id,
      );
      if (existing) {
        return current.map((row) =>
          row === existing ? { ...row, is_visible: !row.is_visible } : row,
        );
      }
      return [
        ...current,
        {
          section_config_id: section.id,
          source_entity_id: item.id,
          source_entity_type: item.entity_type,
          is_visible: true,
          selected_highlight_ids_jsonb: {
            highlight_ids: item.highlights.map((highlight) => highlight.id),
          },
        },
      ];
    });
  }

  function toggleHighlight(section: Section, item: ProfileItem, highlightId: string) {
    setDirty(true);
    setSelections((current) =>
      current.map((row) => {
        if (row.section_config_id !== section.id || row.source_entity_id !== item.id) {
          return row;
        }
        const ids = new Set(row.selected_highlight_ids_jsonb?.highlight_ids ?? []);
        if (ids.has(highlightId)) {
          ids.delete(highlightId);
        } else {
          ids.add(highlightId);
        }
        return { ...row, selected_highlight_ids_jsonb: { highlight_ids: [...ids] } };
      }),
    );
  }

  return (
    <main id="main">
      <h1>{role || title || "Resume"}</h1>
      <p>{RESUME_LAYOUT_NOTE}</p>
      {error ? <p role="alert">{error}</p> : null}
      <div>
        <section aria-label="Section order">
          <h2>Sections</h2>
          <ol>
            {sections.map((section, index) => (
              <li key={section.id}>
                <label>
                  <input
                    type="checkbox"
                    checked={section.is_visible}
                    onChange={() => {
                      setDirty(true);
                      setSections((current) =>
                        current.map((row) =>
                          row.id === section.id ? { ...row, is_visible: !row.is_visible } : row,
                        ),
                      );
                    }}
                  />
                  {section.display_heading_override || section.section_slot_key}
                </label>
                <button
                  type="button"
                  disabled={index === 0}
                  onClick={() => {
                    setDirty(true);
                    setSections((current) => move(current, index, -1));
                  }}
                >
                  Move up
                </button>
                <button
                  type="button"
                  disabled={index === sections.length - 1}
                  onClick={() => {
                    setDirty(true);
                    setSections((current) => move(current, index, 1));
                  }}
                >
                  Move down
                </button>
              </li>
            ))}
          </ol>
          <button type="button" onClick={() => void saveSections()}>
            Save section order
          </button>
        </section>
        <section aria-label="Item picker">
          <h2>Items</h2>
          <p>Choose items from your profile for this role.</p>
          {sections.map((section) => {
            const items = catalog[section.section_slot_key] ?? [];
            if (items.length === 0) {
              return null;
            }
            return (
              <fieldset key={section.id}>
                <legend>{section.section_slot_key}</legend>
                {items.map((item) => {
                  const selected = selections.find(
                    (row) => row.section_config_id === section.id && row.source_entity_id === item.id,
                  );
                  const chosen = new Set(selected?.selected_highlight_ids_jsonb?.highlight_ids ?? []);
                  return (
                    <div key={item.id}>
                      <label>
                        <input
                          type="checkbox"
                          checked={selected?.is_visible === true}
                          onChange={() => toggleItem(section, item)}
                        />
                        {item.label}
                      </label>
                      {item.highlights.map((highlight) => (
                        <label key={highlight.id}>
                          <input
                            type="checkbox"
                            checked={chosen.has(highlight.id)}
                            onChange={() => toggleHighlight(section, item, highlight.id)}
                          />
                          {highlight.text}
                        </label>
                      ))}
                    </div>
                  );
                })}
                <button type="button" onClick={() => void saveItems(section)}>
                  Save {section.section_slot_key.toLowerCase()} items
                </button>
              </fieldset>
            );
          })}
        </section>
        <section aria-label="Draft resume">
          <h2>Draft resume</h2>
          <pre>{previewText}</pre>
        </section>
      </div>
      <section aria-label="Layout">
        <h2>Layout</h2>
        <label>
          Resume layout
          <select value={targetLayout} onChange={(event) => setTargetLayout(event.target.value)}>
            {layouts.map((layout) => (
              <option key={layout.template_id} value={layout.template_id}>
                {layout.display_name}
              </option>
            ))}
          </select>
        </label>
        <button type="button" onClick={() => void switchLayout()}>
          Change layout
        </button>
      </section>
      <section aria-label="Versions">
        <h2>Versions</h2>
        <form onSubmit={(event) => void saveVersion(event)}>
          <label>
            Version label
            <input value={versionLabel} onChange={(event) => setVersionLabel(event.target.value)} />
          </label>
          <button type="submit">Save version</button>
        </form>
        <ul>
          {versions.map((item) => (
            <li key={item.id}>
              {item.version_label} {item.semver}
              <button type="button" onClick={() => void openVersion(item.id)}>
                Open version
              </button>
              <button type="button" onClick={() => void restoreVersion(item.id)}>
                Restore to draft
              </button>
            </li>
          ))}
        </ul>
        {openSnapshot ? (
          <section aria-label="Saved version">
            <h3>Saved version</h3>
            <pre>{openSnapshot}</pre>
          </section>
        ) : null}
      </section>
      <section aria-label="Export">
        <h2>Export</h2>
        <button type="button" disabled={!exportAction.enabled} onClick={() => void exportPdf()}>
          {exportAction.label}
        </button>
        <p aria-live="polite">{exportMessage}</p>
        {downloadUrl ? <a href={downloadUrl}>Download PDF</a> : null}
      </section>
    </main>
  );
}

function move<T>(items: T[], index: number, delta: number): T[] {
  const next = [...items];
  const target = index + delta;
  const current = next[index];
  const swapped = next[target];
  if (current === undefined || swapped === undefined) {
    return items;
  }
  next[index] = swapped;
  next[target] = current;
  return next;
}

function previewLines(value: unknown): string {
  if (!isRecord(value)) {
    return "";
  }
  const header = isRecord(value.header) ? value.header : {};
  const lines = [text(value.label), text(header.full_name), text(header.headline)].filter(Boolean);
  const sections = Array.isArray(value.sections) ? value.sections : [];
  for (const section of sections) {
    if (!isRecord(section) || section.is_visible === false) {
      continue;
    }
    lines.push(text(section.title));
    if (typeof section.text === "string" && section.text) {
      lines.push(section.text);
    }
    const groups = Array.isArray(section.groups) ? section.groups : [];
    for (const group of groups) {
      if (isRecord(group) && Array.isArray(group.names)) {
        lines.push(group.names.filter((name) => typeof name === "string").join(", "));
      }
    }
    const items = Array.isArray(section.items) ? section.items : [];
    for (const item of items) {
      if (!isRecord(item) || item.is_visible === false) {
        continue;
      }
      lines.push(text(item.role_title) || text(item.title) || text(item.name));
      if (Array.isArray(item.highlights)) {
        lines.push(...item.highlights.filter((line) => typeof line === "string"));
      }
    }
  }
  return lines.filter(Boolean).join("\n");
}

function catalogFrom(value: Record<string, unknown>): Record<string, ProfileItem[]> {
  const catalog: Record<string, ProfileItem[]> = {};
  for (const [slot, rows] of Object.entries(value)) {
    catalog[slot] = Array.isArray(rows) ? rows.filter(isProfileItem) : [];
  }
  return catalog;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === "object");
}

function isSection(value: unknown): value is Section {
  return isRecord(value) && typeof value.id === "string" && typeof value.section_slot_key === "string";
}

function isSelection(value: unknown): value is Selection {
  return (
    isRecord(value) &&
    typeof value.section_config_id === "string" &&
    typeof value.source_entity_id === "string" &&
    typeof value.source_entity_type === "string"
  );
}

function isProfileItem(value: unknown): value is ProfileItem {
  return isRecord(value) && typeof value.id === "string" && typeof value.entity_type === "string";
}

function isVersion(value: unknown): value is VersionRow {
  return isRecord(value) && typeof value.id === "string" && typeof value.version_label === "string";
}

function isTemplate(value: unknown): value is TemplateChoice {
  return isRecord(value);
}

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}
