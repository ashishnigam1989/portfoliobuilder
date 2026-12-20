import { describe, expect, it } from "vitest";

import { interpretResolve } from "../../../src/frontend/src/lib/public-document";
import { documentOmitsResumeDownload, exportControl } from "../../../src/frontend/src/lib/resume-studio";

describe("resume export control", () => {
  it("starts export only after a saved version", () => {
    expect(exportControl(0)).toEqual({ enabled: false, label: "Save a version to export" });
    expect(exportControl(1).enabled).toBe(true);
  });

  it("does not copy a resume download URL into the public document", () => {
    const resolution = interpretResolve(200, {
      resolution_outcome: "RESOLVED",
      canonical_url: "https://portfoliobuilder.example/aarav",
      download_url: "https://files.example/resume.pdf",
      snapshot: {
        template: { renderer_key: "portfolio/developer-minimal@v1" },
        seo: { robots_index: true },
        identity: { full_name: "Aarav Shah", headline: "Engineer", contact: {} },
        sections: [],
        download_url: "/api/v1/workspaces/ws/resumes/r/versions/v/exports/e/content",
      },
    });
    expect(resolution.kind).toBe("snapshot");
    expect(documentOmitsResumeDownload(resolution)).toBe(true);
  });
});
