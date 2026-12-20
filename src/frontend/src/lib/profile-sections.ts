/** Section rail for the canonical profile. Hints name empty sections only. */

export const PROFILE_SECTIONS = [
  { slug: "identity", title: "Identity and contact", screen: "SCR-PRF-02" },
  { slug: "experiences", title: "Experience", screen: "SCR-PRF-03" },
  { slug: "educations", title: "Education", screen: "SCR-PRF-04" },
  { slug: "skills", title: "Skills", screen: "SCR-PRF-05" },
  { slug: "projects", title: "Projects", screen: "SCR-PRF-06" },
  { slug: "certifications", title: "Certifications", screen: "SCR-PRF-07" },
  { slug: "publications", title: "Publications", screen: "SCR-PRF-08" },
  { slug: "achievements", title: "Achievements", screen: "SCR-PRF-09" },
  { slug: "services", title: "Services", screen: "SCR-PRF-10" },
  { slug: "testimonials", title: "Testimonials", screen: "SCR-PRF-11" },
  { slug: "custom-sections", title: "Custom sections", screen: "SCR-PRF-12" },
  { slug: "social-links", title: "Social links", screen: "SCR-PRF-13" },
] as const;

export type SectionSlug = (typeof PROFILE_SECTIONS)[number]["slug"];

/** Presence hints. They never name an employer, title, or metric. */
export const SECTION_HINTS: Record<string, string> = {
  headline: "Add a headline when you have one.",
  summary: "Add a summary in your own words.",
  experiences: "Add experience when you have a role to record.",
  educations: "Add education when you have a program to record.",
  skills: "Add skills you already use.",
  projects: "Add a project you already did.",
  certifications: "Add a certification you already earned.",
  publications: "Add a publication you already authored.",
  achievements: "Add an achievement you already received.",
  services: "Add a service you already offer.",
  testimonials: "Add a testimonial a real client gave you.",
  custom_sections: "Add a custom section when you have other facts to record.",
  social_links: "Add a social link you already use.",
};

export function sectionBySlug(slug: string) {
  return PROFILE_SECTIONS.find((section) => section.slug === slug) ?? null;
}
