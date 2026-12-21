import { expect, test } from "@playwright/test";

test("marketing shell renders and links to the other route groups", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Portfolio Builder" })).toBeVisible();
  await page.goto("/templates");
  await expect(page.getByRole("heading", { name: "Templates" })).toBeVisible();
  await expect(page.getByText(/does not close/i)).toBeVisible();
  await page.goto("/");
  await page.getByRole("link", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.goto("/workspaces");
  await expect(page).toHaveURL(/\/login\?return=%2Fworkspaces/);
  await expect(page.getByLabel("Email")).toBeVisible();
  await page.goto("/organizations");
  await expect(page.getByRole("heading", { name: "Organizations" })).toBeVisible();
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/login\?return=%2Fadmin/);
  await expect(page.getByLabel("Email")).toBeVisible();
});

test("profile and media routes require a session", async ({ page }) => {
  await page.goto("/onboarding");
  await expect(page).toHaveURL(/\/login\?return=/);
  await page.goto("/workspaces/00000000-0000-7000-8000-000000000001/profile");
  await expect(page).toHaveURL(/\/login\?return=/);
  await page.goto("/workspaces/00000000-0000-7000-8000-000000000001/media");
  await expect(page).toHaveURL(/\/login\?return=/);
});

test("an unknown public site shows the generic unavailable page", async ({ page }) => {
  const response = await page.goto("/_sites/example");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "This page is not available." })).toBeVisible();
});

test("portfolio studio routes require a session", async ({ page }) => {
  await page.goto("/workspaces/00000000-0000-7000-8000-000000000001/portfolios");
  await expect(page).toHaveURL(/\/login\?return=/);
});

test("resume studio routes require a session", async ({ page }) => {
  await page.goto("/workspaces/00000000-0000-7000-8000-000000000001/resumes");
  await expect(page).toHaveURL(/\/login\?return=/);
});
