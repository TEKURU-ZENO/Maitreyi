import { expect, test } from "@playwright/test";

test.describe("MAITREYI Five Signature Founder Demonstrations", () => {
  test("Landing page launches 1-Click Founder Demo and renders all 5 demonstrations", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.getByText("MAITREYI")).toBeVisible();

    const demoBtn = page.getByRole("button", { name: /Founder Demo/i });
    await expect(demoBtn).toBeVisible();
    await demoBtn.click();

    await page.waitForURL(/\/showcase/);
    await expect(
      page.getByText(/Demo 1 · Adaptive AI\/ML Interview/i),
    ).toBeVisible();
    await expect(
      page.getByText(/Demo 2 · Secure Agentic Repo Lab/i),
    ).toBeVisible();
    await expect(
      page.getByText(/Demo 3 · Candidate A vs Candidate B vs Candidate C/i),
    ).toBeVisible();
    await expect(
      page.getByText(/Demo 4 · Ontology JD-to-Interview/i),
    ).toBeVisible();
    await expect(
      page.getByText(/Demo 5 · Psychometric Validation Benchmark/i),
    ).toBeVisible();

    // Verify Observed vs Not Observed discipline renders cleanly on Candidate A (unassisted)
    await expect(page.getByText("Not Observed").first()).toBeVisible();
  });
});
