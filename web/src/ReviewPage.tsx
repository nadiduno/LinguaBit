import { useEffect, useState } from "react";
import { ApiError, getReview, type ReviewData } from "./api";
import { ErrorBox, StepHeading, secondary } from "./ui";

const TASKS: Record<string, string> = {
  cv: "Currículo",
  correction: "Correção",
  welcome: "Acolhimento",
  conversation: "Conversa",
  neurolearning: "Exercícios",
  audio: "Áudio",
  bot: "Bot",
};

function when(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

export default function ReviewPage() {
  const [data, setData] = useState<ReviewData | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setError(null);
    try {
      setData(await getReview());
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não consegui carregar a fila.");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  return (
    <section aria-labelledby="review-title" className="space-y-8">
      <div>
        <StepHeading id="review-title">Fila de revisão</StepHeading>
        <p className="mt-2 text-slate-800">
          O que precisa do olhar de uma pessoa da equipe. A fila guarda só o tipo de tarefa e o
          motivo, nunca o texto das pessoas.
        </p>
        <button type="button" className={`${secondary} mt-3`} onClick={() => void load()}>
          Atualizar
        </button>
      </div>
      <ErrorBox message={error} />

      <section aria-labelledby="queue-title">
        <h2 id="queue-title" className="text-xl font-bold">
          Registro da fila (últimos 50)
        </h2>
        {data && data.queue.length > 0 ? (
          <table className="mt-3 w-full border-collapse text-left">
            <caption className="sr-only">Itens da fila de revisão, do mais novo ao mais antigo</caption>
            <thead>
              <tr className="border-b border-slate-400">
                <th scope="col" className="py-2 pr-4">Quando</th>
                <th scope="col" className="py-2 pr-4">Tarefa</th>
                <th scope="col" className="py-2">Motivo</th>
              </tr>
            </thead>
            <tbody>
              {data.queue.map((item, i) => (
                <tr key={`${item.at}-${i}`} className="border-b border-slate-200 align-top">
                  <td className="py-2 pr-4 whitespace-nowrap">{when(item.at)}</td>
                  <td className="py-2 pr-4">{TASKS[item.task] ?? item.task}</td>
                  <td className="py-2 font-mono text-sm break-all">{item.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="mt-2">{data ? "A fila está vazia." : "Carregando…"}</p>
        )}
      </section>
    </section>
  );
}
