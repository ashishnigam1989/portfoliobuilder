import { studioClient } from "@/lib/browser-api";

type Result = { response: { ok: boolean }; data?: unknown; error?: unknown };

export async function listSection(workspaceId: string, slug: string): Promise<Result> {
  const client = studioClient();
  const params = { path: { workspace_id: workspaceId } };
  switch (slug) {
    case "experiences":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/experiences", { params });
    case "educations":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/educations", { params });
    case "skills":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/skills", { params });
    case "projects":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/projects", { params });
    case "certifications":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/certifications", { params });
    case "publications":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/publications", { params });
    case "achievements":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/achievements", { params });
    case "services":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/services", { params });
    case "testimonials":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/testimonials", { params });
    case "custom-sections":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/custom-sections", { params });
    case "social-links":
      return client.GET("/api/v1/workspaces/{workspace_id}/profile/social-links", { params });
    default:
      return { response: { ok: false }, error: { detail: "Unknown section" } };
  }
}

export async function createSectionItem(
  workspaceId: string,
  slug: string,
  body: Record<string, string>,
): Promise<Result> {
  const client = studioClient();
  const params = { path: { workspace_id: workspaceId } };
  switch (slug) {
    case "experiences":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/experiences", {
        params,
        body: {
          engagement_type: "FULL_TIME",
          role_title: body.role_title ?? "",
          organization_name: body.organization_name ?? "",
          start_year_month: body.start_year_month ?? "",
          end_year_month: body.end_year_month || null,
          is_current: false,
        },
      });
    case "educations":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/educations", {
        params,
        body: {
          institution_name: body.institution_name ?? "",
          credential_type: body.credential_type ?? "",
          is_current: false,
        },
      });
    case "skills":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/skills", {
        params,
        body: { name: body.name ?? "" },
      });
    case "projects":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/projects", {
        params,
        body: { title: body.title ?? "", is_current: false },
      });
    case "certifications":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/certifications", {
        params,
        body: {
          name: body.name ?? "",
          issuing_organization: body.issuing_organization ?? "",
        },
      });
    case "publications":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/publications", {
        params,
        body: { title: body.title ?? "" },
      });
    case "achievements":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/achievements", {
        params,
        body: { title: body.title ?? "", category: "OTHER" },
      });
    case "services":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/services", {
        params,
        body: { service_title: body.service_title ?? "" },
      });
    case "testimonials":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/testimonials", {
        params,
        body: { author_name: body.author_name ?? "", quote_text: body.quote_text ?? "" },
      });
    case "custom-sections":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/custom-sections", {
        params,
        body: { section_title: body.section_title ?? "" },
      });
    case "social-links":
      return client.POST("/api/v1/workspaces/{workspace_id}/profile/social-links", {
        params,
        body: { platform: "CUSTOM_WEBSITE", url: body.url ?? "" },
      });
    default:
      return { response: { ok: false }, error: { detail: "Unknown section" } };
  }
}
