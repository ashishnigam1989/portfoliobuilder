import type { CSSProperties } from "react";

type PreviewSection = {
  slot_key?: string;
  title?: string;
  items?: { label?: string; is_featured?: boolean }[];
};

type PreviewDocument = {
  label?: string;
  renderer_key?: string;
  identity?: { full_name?: string; headline?: string };
  theme_tokens?: { accent_hex?: string | null; density?: string; palette_preset_id?: string };
  sections?: PreviewSection[];
};

export function DraftPreview({ document }: { document: PreviewDocument }) {
  const accent = document.theme_tokens?.accent_hex ?? "CanvasText";
  const style = { "--draft-accent": accent } as CSSProperties;
  return (
    <article className="draft-preview" data-density={document.theme_tokens?.density} style={style}>
      <p>{document.label ?? "Draft preview"}</p>
      <p>Renderer {document.renderer_key}. This preview does not run custom scripts.</p>
      <h2>{document.identity?.full_name || "Name"}</h2>
      <p>{document.identity?.headline || "Headline"}</p>
      {(document.sections ?? []).map((section) => (
        <section key={section.slot_key}>
          <h3>{section.title}</h3>
          <ul>
            {(section.items ?? []).map((item, index) => (
              <li key={`${section.slot_key}-${index}`}>
                {item.label}
                {item.is_featured ? " (featured)" : ""}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </article>
  );
}
