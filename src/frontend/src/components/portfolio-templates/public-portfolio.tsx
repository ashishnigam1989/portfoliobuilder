import type { CSSProperties } from "react";

import type { PublicDocument } from "@/lib/public-document";
import { personJsonLd } from "@/lib/public-document";

export function PublicPortfolio({
  document,
  abuseUrl,
}: {
  document: PublicDocument;
  abuseUrl: string;
}) {
  const jsonLd = personJsonLd(document);
  const style = { "--draft-accent": "CanvasText" } as CSSProperties;
  return (
    <article className="public-portfolio" style={style}>
      <h1>{document.fullName}</h1>
      <p>{document.headline}</p>
      {document.sections.map((section) => (
        <section key={section.slot_key || section.title}>
          <h2>{section.title}</h2>
          {section.items.length > 0 ? (
            <ul>
              {section.items.map((item, index) => (
                <li key={`${section.slot_key}-${index}`}>
                  {item.label}
                  {item.is_featured ? " (featured)" : ""}
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      ))}
      <footer>
        <a href={abuseUrl}>Report abuse</a>
      </footer>
      {jsonLd ? (
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      ) : null}
    </article>
  );
}
