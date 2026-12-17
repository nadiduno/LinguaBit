// Typed client for the FastAPI app (src/linguabit/web/api.py).
// Every state-changing request carries X-LinguaBit: 1 (the server's CSRF guard).
// The server is stateless: the result lives here, with a signed `state` sent back to download.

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
}

export interface CvView {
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

export interface CvResponse {
  view: CvView;
  state: string;
}

export interface Option {
  id: string;
  title: string;
  text: string;
}

export interface Config {
  demo: boolean;
  cases: Option[];
  jobs: Option[];
}

export interface ReviewData {
  queue: { at: string; task: string; reason: string }[];
}

export interface CvInput {
  file: File | null;
  text: string;
  job: string;
  language: Language;
  // Demo (ADR-0008): a synthetic case and job, plus the access code. Never free text.
  caseId: string;
  jobId: string;
  code: string;
}

export const emptyInput: CvInput = { file: null, text: "", job: "", language: "pt", caseId: "", jobId: "", code: "" };

const GUARD = { "X-LinguaBit": "1" };

function headers(input: CvInput): Record<string, string> {
  return input.code ? { ...GUARD, "X-Demo-Code": input.code } : GUARD;
}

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
  if (input.caseId) {
    data.append("case_id", input.caseId);
    data.append("job_id", input.jobId);
  } else {
    if (input.file) data.append("file", input.file);
    else data.append("text", input.text);
    data.append("job", input.job);
  }
  data.append("language", input.language);
  return data;
}

export async function getConfig(): Promise<Config> {
  return parse(await fetch("/api/config"));
}

export async function estimate(input: CvInput): Promise<Estimate> {
  return parse(await fetch("/api/cv/estimate", { method: "POST", headers: headers(input), body: form(input) }));
}

export async function runCv(input: CvInput): Promise<CvResponse> {
  return parse(await fetch("/api/cv", { method: "POST", headers: headers(input), body: form(input) }));
}

export async function getReview(): Promise<ReviewData> {
  return parse(await fetch("/api/review"));
}

/** Asks the server for the file with only the kept lines, then saves it. */
export async function download(state: string, keep: number[], format: "docx" | "txt"): Promise<void> {
  const response = await fetch("/api/cv/document", {
    method: "POST",
    headers: { ...GUARD, "Content-Type": "application/json" },
    body: JSON.stringify({ state, keep, format }),
  });
  if (!response.ok) await parse(response);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = `curriculo.${format}`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
