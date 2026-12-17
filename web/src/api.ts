// Typed client for the local FastAPI (src/linguabit/web/api.py).
// Every state-changing request carries X-LinguaBit: 1 (the server's CSRF guard).

export type Language = "pt" | "en";

export interface Estimate {
  estimate: {
    calls: number;
    input_tokens: number;
    max_output_tokens: number;
    model: string;
    usd_max: number;
    secondary_model: string | null;
    usd_max_secondary: number | null;
  };
  providers: string[];
  message: string;
}

export interface Row {
  index: number;
  section: string;
  section_title: string;
  before: string;
  after: string;
  evidence: { id: string; text: string }[];
  kind: "reenquadramento" | "reescrita";
  kind_label: string;
  keep: boolean;
}

export interface CvView {
  id: string;
  language: Language;
  personal_lines: string[];
  rows: Row[];
  blocked: { text: string; reasons: string[] }[];
  questions: string[];
  notes: string[];
  scorecard: {
    items: { requirement: string; status: string; status_label: string }[];
    next_step: string;
  } | null;
  needs_review: boolean;
  review_reasons: string[];
}

export interface ReviewData {
  queue: { at: string; task: string; reason: string }[];
  sessions: { id: string; reasons: string[] }[];
}

export interface CvInput {
  file: File | null;
  text: string;
  job: string;
  language: Language;
}

const GUARD = { "X-LinguaBit": "1" };

export class ApiError extends Error {}

async function parse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = "Algo não funcionou. Tente de novo daqui a pouco.";
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* keep the generic message */
    }
    throw new ApiError(detail);
  }
  return (await response.json()) as T;
}

function form(input: CvInput): FormData {
  const data = new FormData();
  if (input.file) data.append("file", input.file);
  else data.append("text", input.text);
  data.append("job", input.job);
  data.append("language", input.language);
  return data;
}

export async function estimate(input: CvInput): Promise<Estimate> {
  return parse(await fetch("/api/cv/estimate", { method: "POST", headers: GUARD, body: form(input) }));
}

export async function runCv(input: CvInput): Promise<CvView> {
  return parse(await fetch("/api/cv", { method: "POST", headers: GUARD, body: form(input) }));
}

export async function getCv(id: string): Promise<CvView> {
  return parse(await fetch(`/api/cv/${encodeURIComponent(id)}`));
}

export async function setKeep(id: string, index: number, keep: boolean): Promise<CvView> {
  return parse(
    await fetch(`/api/cv/${encodeURIComponent(id)}/lines/${index}`, {
      method: "PATCH",
      headers: { ...GUARD, "Content-Type": "application/json" },
      body: JSON.stringify({ keep }),
    }),
  );
}

export async function deleteCv(id: string): Promise<void> {
  const response = await fetch(`/api/cv/${encodeURIComponent(id)}`, { method: "DELETE", headers: GUARD });
  if (!response.ok && response.status !== 404) throw new ApiError("Não consegui apagar. Tente de novo.");
}

export async function getReview(): Promise<ReviewData> {
  return parse(await fetch("/api/review"));
}

export function downloadUrl(id: string, format: "docx" | "txt"): string {
  return `/api/cv/${encodeURIComponent(id)}/download/${format}`;
}
