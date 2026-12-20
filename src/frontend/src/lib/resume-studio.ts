/** Resume studio decisions that do not need a browser. */

export function exportControl(savedVersionCount: number): { enabled: boolean; label: string } {
  if (savedVersionCount < 1) {
    return { enabled: false, label: "Save a version to export" };
  }
  return { enabled: true, label: "Export PDF" };
}

export function documentOmitsResumeDownload(value: unknown): boolean {
  const encoded = JSON.stringify(value);
  return !encoded.includes("download_url") && !encoded.includes("/exports/");
}

export const RESUME_LAYOUT_NOTE =
  "These layouts are starter data. The number of resume layouts is still an open question.";
