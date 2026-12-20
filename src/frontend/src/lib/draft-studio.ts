export const PREVIEW_FRAME_WIDTHS = [320, 768, 1280] as const;

export const CATALOG_FALLBACK =
  "This starter catalog is reference data. The number of templates does not close the open template-count question.";

export function catalogIsReferenceData(note: string): boolean {
  const lower = note.toLowerCase();
  return lower.includes("does not close") && !lower.includes("final count");
}
