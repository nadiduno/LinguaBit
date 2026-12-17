import { useEffect, useState } from "react";
import CvPage from "./CvPage";
import ReviewPage from "./ReviewPage";

type Route = { page: "cv"; id?: string } | { page: "review" };

function readRoute(): Route {
  const hash = window.location.hash.replace(/^#\/?/, "");
  if (hash === "revisao") return { page: "review" };
  const match = /^curriculo\/([\w-]+)$/.exec(hash);
  return match ? { page: "cv", id: match[1] } : { page: "cv" };
}

const linkBase =
  "rounded px-3 py-2 underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-800";

export default function App() {
  const [route, setRoute] = useState<Route>(readRoute);

  useEffect(() => {
    const onHash = () => setRoute(readRoute());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    document.title =
      route.page === "review" ? "Fila de revisão · LinguaBit" : "Currículo · LinguaBit";
  }, [route.page]);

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
            LinguaBit <span className="font-normal text-slate-700">· currículo fiel</span>
          </p>
          <nav aria-label="Principal">
            <ul className="flex flex-wrap gap-1">
              <li>
                <a
                  href="#/"
                  className={linkBase}
                  aria-current={route.page === "cv" ? "page" : undefined}
                >
                  Montar currículo
                </a>
              </li>
              <li>
                <a
                  href="#/revisao"
                  className={linkBase}
                  aria-current={route.page === "review" ? "page" : undefined}
                >
                  Fila de revisão
                </a>
              </li>
            </ul>
          </nav>
        </div>
      </header>
      <main id="conteudo" tabIndex={-1} className="mx-auto max-w-4xl px-4 py-6 focus:outline-none">
        {route.page === "review" ? (
          <ReviewPage />
        ) : (
          <CvPage key={route.id ?? "new"} openId={route.id} />
        )}
      </main>
      <footer className="mx-auto max-w-4xl px-4 py-6 text-sm text-slate-700">
        Roda só neste computador. Nada é enviado sem você confirmar. O currículo fica na memória
        até você baixar ou apagar.
      </footer>
    </>
  );
}
