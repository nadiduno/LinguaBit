import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const ACCOUNT = "Vendo arepas por encomenda.\nAtendo clientes pelo WhatsApp.";
const JOB = "Atendente de loja. Atendimento ao público. Sistema de caixa.";

async function expectAccessible(page: Page, step: string) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const summary = results.violations.map((v) => `${v.id}: ${v.nodes.length} (${v.help})`);
  expect(summary, `axe violations on "${step}"`).toEqual([]);
}

async function fillAndEstimate(page: Page) {
  await page.goto("/");
  await page.getByLabel("O que você faz e já fez").fill(ACCOUNT);
  await page.getByLabel("Vaga que você quer (opcional)").fill(JOB);
  await page.getByRole("button", { name: "Ver custo estimado" }).click();
  await expect(page.getByRole("heading", { name: "Antes de começar: o custo" })).toBeFocused();
}

test("full flow: estimate first, then before/after/evidence/type, decide, download", async ({ page }) => {
  await page.goto("/");
  await expectAccessible(page, "form");

  await fillAndEstimate(page);
  await expect(page.getByText(/Custo máximo estimado: US\$/)).toBeVisible();
  await expectAccessible(page, "estimate");

  await page.getByRole("button", { name: "Montar currículo" }).click();
  const title = page.getByRole("heading", { name: "Seu currículo: revise antes de usar" });
  await expect(title).toBeFocused();

  const first = page.getByRole("article").first();
  await expect(first.getByText("Vendo arepas por encomenda.", { exact: true })).toBeVisible();
  await expect(first.getByText("Reenquadramento aprovado:")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Linhas que não entraram" })).toBeVisible();
  await expect(page.getByText("Usa um cargo maior do que o que você contou")).toBeVisible();
  await expect(page.getByText("Ainda não aparece:").first()).toBeVisible();
  await expectAccessible(page, "result");

  const second = page.getByRole("article").nth(1);
  await second.getByLabel("Manter esta linha no currículo").uncheck();
  await expect(page.getByRole("heading", { name: /1 de 2 marcadas/ })).toBeVisible();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Baixar TXT" }).click(),
  ]);
  const path = await download.path();
  const { readFile } = await import("node:fs/promises");
  const txt = await readFile(path, "utf-8");
  expect(txt).toContain("arepas");
  expect(txt).not.toContain("WhatsApp");
  expect(txt).not.toContain("Gerente");
});

test("delete my data: confirm dialog, focus, escape, then gone", async ({ page }) => {
  await fillAndEstimate(page);
  await page.getByRole("button", { name: "Montar currículo" }).click();
  await expect(page.getByRole("heading", { name: "Seu currículo: revise antes de usar" })).toBeFocused();

  await page.getByRole("button", { name: "Apagar meus dados" }).click();
  const dialog = page.getByRole("dialog", { name: "Apagar tudo?" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Cancelar" })).toBeFocused();
  await expectAccessible(page, "confirm dialog");
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();

  await page.getByRole("button", { name: "Apagar meus dados" }).click();
  await dialog.getByRole("button", { name: "Sim, apagar" }).click();
  await expect(page.getByRole("heading", { name: "Pronto. Apaguei todos os seus dados." })).toBeFocused();
  await expectAccessible(page, "deleted");
  await expect(page.getByText("arepas")).toHaveCount(0); // nothing left in the page
  await page.getByRole("button", { name: "Começar de novo" }).click();
  await expect(page.getByLabel("O que você faz e já fez")).toHaveValue("");
});

test("keyboard only: skip link, form controls in order, submit with Enter", async ({ page, isMobile }) => {
  test.skip(isMobile, "keyboard navigation is checked on desktop");
  await page.goto("/");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Pular para o conteúdo" });
  await expect(skip).toBeFocused();
  await expect(skip).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page.locator("#conteudo")).toBeFocused();

  const expected = [
    "Escrever aqui",
    "O que você faz e já fez",
    "Vaga que você quer (opcional)",
    "Idioma do currículo",
    "Ver custo estimado",
  ];
  const seen: string[] = [];
  for (let i = 0; i < 6 && seen.length < expected.length; i++) {
    await page.keyboard.press("Tab");
    const name = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el) return "";
      const labelled = (el as HTMLInputElement).labels?.[0]?.textContent ?? "";
      return (labelled || el.textContent || "").trim();
    });
    if (name) seen.push(name);
  }
  expect(seen).toEqual(expected);

  await page.getByLabel("O que você faz e já fez").fill(ACCOUNT);
  await page.getByRole("button", { name: "Ver custo estimado" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Antes de começar: o custo" })).toBeFocused();
});

test("reflow: no horizontal scroll at 320px (WCAG 1.4.10, same as 400% zoom)", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await fillAndEstimate(page);
  await page.getByRole("button", { name: "Montar currículo" }).click();
  await expect(page.getByRole("heading", { name: "Seu currículo: revise antes de usar" })).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});

test("review queue lists what needs a person, without people's text", async ({ page }) => {
  await fillAndEstimate(page);
  await page.getByRole("button", { name: "Montar currículo" }).click();
  await expect(page.getByRole("heading", { name: "Seu currículo: revise antes de usar" })).toBeFocused();

  await page.getByRole("link", { name: "Fila de revisão" }).click();
  await expect(page.getByRole("heading", { name: "Fila de revisão" })).toBeFocused();
  await expect(page.getByRole("cell", { name: "Currículo" }).first()).toBeVisible();
  await expect(page.getByText("arepas")).toHaveCount(0);
  await expectAccessible(page, "review");
});
