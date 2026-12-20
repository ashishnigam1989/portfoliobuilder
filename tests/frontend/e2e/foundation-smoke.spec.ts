import { expect, test } from "@playwright/test";

test("marketing shell renders and links to the other route groups", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Portfolio Builder" })).toBeVisible();
  await page.getByRole("link", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.goto("/workspaces");
  await expect(page).toHaveURL(/\/login\?return=%2Fworkspaces/);
  await expect(page.getByLabel("Email")).toBeVisible();
  await page.goto("/organizations");
  await expect(page.getByRole("heading", { name: "Organizations" })).toBeVisible();
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Admin" })).toBeVisible();
});

test("public site route stays unpublished", async ({ page }) => {
  await page.goto("/_sites/example");
  await expect(page.getByRole("heading", { name: "Portfolio unpublished" })).toBeVisible();
});
