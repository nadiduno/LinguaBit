import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Demo mode (ADR-0008): synthetic stories only, access code, result kept only in the page.
const CODE = "e2e-demo-code"; // tests/web/e2e_server.py

async function expectAccessible(page: Page, step: string) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const summary = results.violations.map((v) => `${v.id}: ${v.nodes.length} (${v.help})`);
  expect(summary, `axe violations on "${step}"`).toEqual([]);
}

test("demo: no free text or upload, no review queue link", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Esta é uma demonstração com histórias fictícias.")).toBeVisible();
  await expect(page.locator("textarea")).toHaveCount(0);
  await expect(page.locator('input[type="file"]')).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Fila de revisão" })).toHaveCount(0);
  await expectAccessible(page, "demo form");
});

test("demo: wrong access code is explained", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("História fictícia").selectOption({ label: "Relato sem números" });
  await page.getByLabel("Código de acesso").fill("errado");
  await page.getByRole("button", { name: "Ver custo estimado" }).click();
  await expect(page.getByRole("alert")).toContainText("Código de acesso da demonstração incorreto");
});

test("demo: synthetic story to resume, decide, download, erase", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("História fictícia").selectOption({ label: "Trabalho informal reenquadrado com evidência" });
  await expect(page.locator("blockquote").first()).toContainText("caderno");
  await page.getByLabel("Vaga fictícia (opcional)").selectOption({ label: "Atendente de loja" });
  await page.getByLabel("Código de acesso").fill(CODE);
  await page.getByRole("button", { name: "Ver custo estimado" }).click();
  await expect(page.getByText("plano gratuito: custo US$ 0,00")).toBeVisible();

  await page.getByRole("button", { name: "Montar currículo" }).click();
  await expect(page.getByRole("heading", { name: "Seu currículo: revise antes de usar" })).toBeFocused();
  await expect(page.getByText("Na versão real, uma pessoa da equipe revisaria")).toBeVisible();
  await expectAccessible(page, "demo result");

  await page.getByRole("article").nth(1).getByLabel("Manter esta linha no currículo").uncheck();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Baixar TXT" }).click(),
  ]);
  const { readFile } = await import("node:fs/promises");
  const txt = await readFile(await download.path(), "utf-8");
  expect(txt).toContain("arepas");
  expect(txt).not.toContain("WhatsApp");

  await page.getByRole("button", { name: "Apagar meus dados" }).click();
  await page.getByRole("dialog", { name: "Apagar tudo?" }).getByRole("button", { name: "Sim, apagar" }).click();
  await expect(page.getByRole("heading", { name: "Pronto. Apaguei todos os seus dados." })).toBeFocused();
});
