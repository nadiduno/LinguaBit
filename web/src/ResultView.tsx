import { useRef, useState } from "react";
import { ApiError, download, type CvView } from "./api";
import { ErrorBox, StepHeading, danger, primary, secondary } from "./ui";

interface Props {
  cv: CvView;
  state: string;
  keep: boolean[];
  demo: boolean;
  onKeep: (keep: boolean[]) => void;
  onDelete: () => void;
}

const STATUS_STYLE: Record<string, string> = {
  atende: "border-green-700 bg-green-50",
  parcial: "border-amber-700 bg-amber-50",
  lacuna: "border-slate-600 bg-slate-50",
  ignorado: "border-slate-400 bg-white",
};

export default function ResultView({ cv, state, keep, demo, onKeep, onDelete }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const kept = keep.filter(Boolean).length;

  // The choice lives only in this page: nothing is sent until the download (ADR-0008).
  function toggle(index: number, value: boolean) {
    onKeep(keep.map((k, i) => (i === index ? value : k)));
  }

  async function save(format: "docx" | "txt") {
    setError(null);
    setBusy(true);
    try {
      await download(
        state,
        keep.flatMap((k, i) => (k ? [i] : [])),
        format,
      );
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não consegui gerar o arquivo. Tente de novo.");
    } finally {
      setBusy(false);
    }
  }

  function openConfirm() {
    dialog.current?.showModal();
    cancel.current?.focus(); // safe default in a destructive dialog
  }

  return (
    <section aria-labelledby="result-title" className="space-y-8">
      <div>
        <StepHeading id="result-title">Seu currículo: revise antes de usar</StepHeading>
        <p className="mt-2 text-slate-800">
          Cada linha mostra o que você contou (antes), como ficou (depois), de onde veio
          (evidência) e o tipo de mudança. Desmarque o que não quiser no arquivo.
        </p>
        {cv.personal_lines.length > 0 ? (
          <p className="mt-2 text-slate-700">
            Dados pessoais no topo do arquivo: <strong>{cv.personal_lines.join(" · ")}</strong>
          </p>
        ) : null}
      </div>

      {cv.needs_review ? (
        <div className="rounded-md border-l-4 border-amber-700 bg-amber-50 p-4">
          <h2 className="font-semibold">
            {demo ? "Na versão real, uma pessoa da equipe revisaria" : "Uma pessoa da equipe vai revisar"}
          </h2>
          <ul className="mt-2 list-disc pl-6">
            {cv.review_reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {cv.notes.map((note) => (
        <p key={note} className="rounded-md border-l-4 border-blue-700 bg-blue-50 p-4">
          {note}
        </p>
      ))}

      <ErrorBox message={error} />

      <section aria-labelledby="lines-title">
        <h2 id="lines-title" className="text-xl font-bold">
          Linhas do currículo ({kept} de {cv.rows.length} marcadas)
        </h2>
        <ol className="mt-4 space-y-4">
          {cv.rows.map((row) => (
            <li key={row.index}>
              <article
                aria-labelledby={`row-${row.index}`}
                className={`rounded-lg border p-4 ${keep[row.index] ? "border-slate-400" : "border-dashed border-slate-400 bg-slate-50"}`}
              >
                <h3 id={`row-${row.index}`} className="font-semibold">
                  {row.section_title}: {row.after}
                </h3>
                <dl className="mt-3 grid gap-x-4 gap-y-2 sm:grid-cols-[8rem_1fr]">
                  <dt className="font-semibold text-slate-700">Antes</dt>
                  <dd>{row.before || "—"}</dd>
                  <dt className="font-semibold text-slate-700">Depois</dt>
                  <dd>{row.after}</dd>
                  <dt className="font-semibold text-slate-700">Evidência</dt>
                  <dd>
                    <ul>
                      {row.evidence.map((e) => (
                        <li key={e.id}>
                          <span className="font-mono text-sm">{e.id}</span>: “{e.text}”
                        </li>
                      ))}
                    </ul>
                  </dd>
                  <dt className="font-semibold text-slate-700">Tipo</dt>
                  <dd>{row.kind_label}</dd>
                </dl>
                <label className="mt-3 flex min-h-11 items-center gap-2 font-semibold">
                  <input
                    type="checkbox"
                    className="size-5"
                    checked={keep[row.index] ?? false}
                    onChange={(e) => void toggle(row.index, e.target.checked)}
                  />
                  Manter esta linha no currículo
                </label>
              </article>
            </li>
          ))}
        </ol>
      </section>

      {cv.blocked.length > 0 ? (
        <section aria-labelledby="blocked-title">
          <h2 id="blocked-title" className="text-xl font-bold">
            Linhas que não entraram
          </h2>
          <p className="mt-1 text-slate-800">
            Elas não têm base no que você contou. Isso protege você na entrevista.
          </p>
          <ul className="mt-3 space-y-3">
            {cv.blocked.map((b) => (
              <li key={b.text} className="rounded-md border border-slate-400 p-3">
                <p>
                  <del>{b.text}</del>
                </p>
                <p className="mt-1 text-sm text-slate-800">Motivo: {b.reasons.join("; ")}</p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {cv.questions.length > 0 ? (
        <section aria-labelledby="questions-title">
          <h2 id="questions-title" className="text-xl font-bold">
            Perguntas para deixar o currículo mais forte
          </h2>
          <ul className="mt-3 list-disc space-y-1 pl-6">
            {cv.questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </section>
      ) : null}

      {cv.scorecard ? (
        <section aria-labelledby="score-title">
          <h2 id="score-title" className="text-xl font-bold">
            Comparação com a vaga
          </h2>
          <ul className="mt-3 space-y-2">
            {cv.scorecard.items.map((item) => (
              <li
                key={item.requirement}
                className={`rounded-md border-l-4 p-3 ${STATUS_STYLE[item.status] ?? "border-slate-400"}`}
              >
                <strong>{item.status_label}:</strong> {item.requirement}
              </li>
            ))}
          </ul>
          <p className="mt-3">{cv.scorecard.next_step}</p>
        </section>
      ) : null}

      <section aria-labelledby="download-title" className="rounded-lg bg-slate-50 p-4">
        <h2 id="download-title" className="text-xl font-bold">
          Baixar
        </h2>
        <p className="mt-1 text-slate-800">
          Só entram as linhas marcadas. Leia o arquivo antes de enviar a qualquer empresa: quem
          envia é você.
        </p>
        <div className="mt-4 flex flex-wrap gap-3">
          <button type="button" className={primary} disabled={busy} onClick={() => void save("docx")}>
            Baixar DOCX (Word)
          </button>
          <button type="button" className={secondary} disabled={busy} onClick={() => void save("txt")}>
            Baixar TXT
          </button>
        </div>
      </section>

      <section aria-labelledby="erase-title">
        <h2 id="erase-title" className="text-xl font-bold">
          Seus dados
        </h2>
        <p className="mt-1 text-slate-800">
          {demo
            ? "Quando terminar, apague. O resultado sai desta página; o servidor não guarda nada."
            : "Quando terminar, apague. O currículo e o seu relato saem da memória deste computador."}
        </p>
        <button type="button" className={`${danger} mt-3`} onClick={openConfirm}>
          Apagar meus dados
        </button>
      </section>

      <dialog
        ref={dialog}
        aria-labelledby="confirm-title"
        aria-describedby="confirm-text"
        className="m-auto max-w-md rounded-lg p-6 backdrop:bg-slate-900/60"
      >
        <h2 id="confirm-title" className="text-xl font-bold">
          Apagar tudo?
        </h2>
        <p id="confirm-text" className="mt-2">
          O currículo e o seu relato vão ser apagados. Os arquivos que você já baixou continuam
          com você.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <button
            type="button"
            className={danger}
            onClick={() => {
              dialog.current?.close();
              onDelete();
            }}
          >
            Sim, apagar
          </button>
          <button type="button" ref={cancel} className={secondary} onClick={() => dialog.current?.close()}>
            Cancelar
          </button>
        </div>
      </dialog>
    </section>
  );
}
