import { useId, useState, type FormEvent } from "react";
import {
  ApiError,
  emptyInput,
  estimate,
  runCv,
  type Config,
  type CvInput,
  type CvView,
  type Estimate,
  type Language,
} from "./api";
import DemoFields from "./DemoFields";
import ResultView from "./ResultView";
import { ErrorBox, StepHeading, field, primary, secondary } from "./ui";

type Step =
  | { name: "form" }
  | { name: "estimate"; estimate: Estimate }
  | { name: "running" }
  | { name: "result"; cv: CvView; state: string; keep: boolean[] }
  | { name: "deleted" };

function message(error: unknown): string {
  return error instanceof ApiError ? error.message : "Não consegui falar com o LinguaBit. Ele está ligado?";
}

export default function CvPage({ config }: { config: Config }) {
  const [step, setStep] = useState<Step>({ name: "form" });
  const [input, setInput] = useState<CvInput>(emptyInput);
  const [mode, setMode] = useState<"text" | "file">("text");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const ids = { text: useId(), textHint: useId(), file: useId(), fileHint: useId(), job: useId(), lang: useId() };

  async function onEstimate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const payload = config.demo
        ? { ...input, file: null, text: "", job: "" }
        : mode === "file"
          ? { ...input, text: "" }
          : { ...input, file: null };
      setInput(payload);
      setStep({ name: "estimate", estimate: await estimate(payload) });
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  async function onRun() {
    setError(null);
    setStep({ name: "running" });
    try {
      const { view, state } = await runCv(input);
      setStep({ name: "result", cv: view, state, keep: view.rows.map(() => true) });
    } catch (e) {
      setError(message(e));
      setStep({ name: "form" });
    }
  }

  // Stateless server (ADR-0008): the result exists only in this page, so forgetting it here
  // deletes it. The access code is kept so the demo can start again.
  function onDelete() {
    setError(null);
    setInput({ ...emptyInput, code: input.code });
    setStep({ name: "deleted" });
  }

  if (step.name === "running") {
    return (
      <section aria-busy="true" aria-labelledby="running-title">
        <StepHeading id="running-title">Montando seu currículo…</StepHeading>
        <p role="status" className="mt-4">
          Estou lendo o que você contou e escrevendo cada linha com base nas suas palavras. Pode
          levar até um minuto.
        </p>
      </section>
    );
  }

  if (step.name === "result") {
    return (
      <>
        <ErrorBox message={error} />
        <ResultView
          cv={step.cv}
          state={step.state}
          keep={step.keep}
          demo={config.demo}
          onKeep={(keep) => setStep({ ...step, keep })}
          onDelete={onDelete}
        />
      </>
    );
  }

  if (step.name === "deleted") {
    return (
      <section aria-labelledby="deleted-title">
        <StepHeading id="deleted-title">Pronto. Apaguei todos os seus dados.</StepHeading>
        <p className="mt-4">
          O currículo e o seu relato não estão mais nesta página, e o servidor não guarda nada.
        </p>
        <button type="button" className={`${primary} mt-6`} onClick={() => setStep({ name: "form" })}>
          Começar de novo
        </button>
      </section>
    );
  }

  if (step.name === "estimate") {
    return (
      <section aria-labelledby="estimate-title">
        <StepHeading id="estimate-title">Antes de começar: o custo</StepHeading>
        <p className="mt-4 rounded-md border-l-4 border-blue-700 bg-blue-50 p-4">{step.estimate.message}</p>
        <p className="mt-3 text-slate-700">
          {config.demo
            ? "Exemplo fictício. Os nomes e contatos dele também não são enviados ao modelo."
            : "Seu nome e seus contatos não são enviados ao modelo. Eles só voltam no arquivo final."}
        </p>
        <ErrorBox message={error} />
        <div className="mt-6 flex flex-wrap gap-3">
          <button type="button" className={primary} onClick={onRun}>
            Montar currículo
          </button>
          <button type="button" className={secondary} onClick={() => setStep({ name: "form" })}>
            {config.demo ? "Voltar e escolher outro exemplo" : "Voltar e mudar o texto"}
          </button>
        </div>
      </section>
    );
  }

  return (
    <section aria-labelledby="form-title">
      <StepHeading id="form-title">Seu currículo, com a sua história</StepHeading>
      <p className="mt-2 text-slate-800">
        {config.demo
          ? "Demonstração: escolha a história de uma pessoa fictícia e veja como o LinguaBit monta o currículo só com o que ela contou."
          : "Conte o que você faz e já fez, do seu jeito. O LinguaBit só usa o que você contou: nada é inventado, e você decide o que entra."}
      </p>
      <ErrorBox message={error} />
      <form className="mt-6 space-y-6" onSubmit={onEstimate} noValidate>
        {config.demo ? (
          <DemoFields config={config} input={input} onChange={setInput} />
        ) : (
          <LocalFields input={input} mode={mode} ids={ids} onMode={setMode} onChange={setInput} />
        )}

        <div>
          <label htmlFor={ids.lang} className="font-semibold">
            Idioma do currículo
          </label>
          <select
            id={ids.lang}
            className={`${field} sm:w-64`}
            value={input.language}
            onChange={(e) => setInput({ ...input, language: e.target.value as Language })}
          >
            <option value="pt">Português</option>
            <option value="en">Inglês</option>
          </select>
        </div>

        <button type="submit" className={primary} disabled={busy}>
          {busy ? "Calculando…" : "Ver custo estimado"}
        </button>
      </form>
    </section>
  );
}

interface LocalProps {
  input: CvInput;
  mode: "text" | "file";
  ids: Record<"text" | "textHint" | "file" | "fileHint" | "job", string>;
  onMode: (mode: "text" | "file") => void;
  onChange: (input: CvInput) => void;
}

/** Local web only: free text or a file. Never shown in the public demo. */
function LocalFields({ input, mode, ids, onMode, onChange }: LocalProps) {
  const setInput = onChange;
  const setMode = onMode;
  return (
    <>
        <fieldset>
          <legend className="font-semibold">Como você quer começar?</legend>
          <div className="mt-2 flex flex-wrap gap-4">
            <label className="flex min-h-11 items-center gap-2">
              <input
                type="radio"
                name="mode"
                className="size-5"
                checked={mode === "text"}
                onChange={() => setMode("text")}
              />
              Escrever aqui
            </label>
            <label className="flex min-h-11 items-center gap-2">
              <input
                type="radio"
                name="mode"
                className="size-5"
                checked={mode === "file"}
                onChange={() => setMode("file")}
              />
              Enviar um arquivo
            </label>
          </div>
        </fieldset>

        {mode === "text" ? (
          <div>
            <label htmlFor={ids.text} className="font-semibold">
              O que você faz e já fez
            </label>
            <p id={ids.textHint} className="text-sm text-slate-700">
              Exemplo: “Vendo arepas por encomenda há 3 anos. Atendo clientes pelo WhatsApp.”
            </p>
            <textarea
              id={ids.text}
              aria-describedby={ids.textHint}
              rows={8}
              className={field}
              value={input.text}
              onChange={(e) => setInput({ ...input, text: e.target.value })}
            />
          </div>
        ) : (
          <div>
            <label htmlFor={ids.file} className="font-semibold">
              Arquivo do currículo
            </label>
            <p id={ids.fileHint} className="text-sm text-slate-700">
              PDF, DOCX ou TXT, até 5 MB.
            </p>
            <input
              id={ids.file}
              type="file"
              accept=".pdf,.docx,.txt"
              aria-describedby={ids.fileHint}
              className={field}
              onChange={(e) => setInput({ ...input, file: e.target.files?.[0] ?? null })}
            />
          </div>
        )}

        <div>
          <label htmlFor={ids.job} className="font-semibold">
            Vaga que você quer (opcional)
          </label>
          <textarea
            id={ids.job}
            rows={4}
            className={field}
            value={input.job}
            onChange={(e) => setInput({ ...input, job: e.target.value })}
          />
        </div>

    </>
  );
}
