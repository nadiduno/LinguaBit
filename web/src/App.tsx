import { useEffect, useState } from "react";
import { getConfig, type Config } from "./api";
import CvPage from "./CvPage";
import ReviewPage from "./ReviewPage";
import { ErrorBox } from "./ui";

type Route = { page: "cv" } | { page: "review" };

function readRoute(): Route {
  const hash = window.location.hash.replace(/^#\/?/, "");
  return hash === "revisao" ? { page: "review" } : { page: "cv" };
}

const linkBase =
  "rounded px-3 py-2 underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-800";

export default function App() {
  const [route, setRoute] = useState<Route>(readRoute);
  const [config, setConfig] = useState<Config | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getConfig()
      .then(setConfig)
      .catch(() => setError("Não consegui falar com o LinguaBit. Ele está ligado?"));
  }, []);

  const page = config?.demo ? "cv" : route.page; // the demo has no review queue (ADR-0008)

  useEffect(() => {
    const onHash = () => setRoute(readRoute());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    document.title =
      page === "review" ? "Fila de revisão · LinguaBit" : "Currículo · LinguaBit";
  }, [page]);

  return (
    <>
      <a
        href="#conteudo"
        onClick={(e) => {
          // Routing uses the URL hash, so only move focus: do not navigate.
          e.preventDefault();
          document.getElementById("conteudo")?.focus();
        }}
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-10 focus:rounded focus:bg-white focus:px-4 focus:py-2 focus:text-blue-900 focus:outline-2 focus:outline-blue-800"
      >
        Pular para o conteúdo
      </a>
      <header className="border-b border-slate-300 bg-slate-50">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-2 px-4 py-3">
          <p className="text-lg font-bold">
            LinguaBit{" "}
            <span className="font-normal text-slate-700">
              · currículo fiel{config?.demo ? " · demonstração" : ""}
            </span>
          </p>
          <nav aria-label="Principal">
            <ul className="flex flex-wrap gap-1">
              <li>
                <a
                  href="#/"
                  className={linkBase}
                  aria-current={page === "cv" ? "page" : undefined}
                >
                  Montar currículo
                </a>
              </li>
              {config && !config.demo ? (
                <li>
                  <a
                    href="#/revisao"
                    className={linkBase}
                    aria-current={page === "review" ? "page" : undefined}
                  >
                    Fila de revisão
                  </a>
                </li>
              ) : null}
            </ul>
          </nav>
        </div>
      </header>
      <main id="conteudo" tabIndex={-1} className="mx-auto max-w-4xl px-4 py-6 focus:outline-none">
        <ErrorBox message={error} />
        {config === null ? (
          error ? null : <p role="status">Carregando…</p>
        ) : page === "review" ? (
          <ReviewPage />
        ) : (
          <CvPage config={config} />
        )}
      </main>
      <footer className="mx-auto max-w-4xl px-4 py-6 text-sm text-slate-700">
        {config?.demo
          ? "Demonstração com histórias fictícias. O servidor não guarda nada: o resultado fica só nesta página."
          : "Roda só neste computador. Nada é enviado sem você confirmar. O currículo fica só nesta página até você apagar ou fechar."}
      </footer>
    </>
  );
}
