import { useId } from "react";
import type { Config, CvInput } from "./api";
import { field } from "./ui";

interface Props {
  config: Config;
  input: CvInput;
  onChange: (input: CvInput) => void;
}

/** Public demo (ADR-0008): only synthetic stories and jobs, plus the access code.
 *  There is no free text field and no upload, so no real data can be sent. */
export default function DemoFields({ config, input, onChange }: Props) {
  const ids = { notice: useId(), story: useId(), storyText: useId(), job: useId(), jobText: useId(), code: useId(), codeHint: useId() };
  const story = config.cases.find((c) => c.id === input.caseId);
  const job = config.jobs.find((j) => j.id === input.jobId);

  return (
    <>
      <p id={ids.notice} className="rounded-md border-l-4 border-amber-700 bg-amber-50 p-4">
        Esta é uma demonstração com histórias fictícias. Não dá para enviar dados reais aqui.
      </p>

      <div>
        <label htmlFor={ids.story} className="font-semibold">
          História fictícia
        </label>
        <select
          id={ids.story}
          className={field}
          value={input.caseId}
          aria-describedby={story ? ids.storyText : undefined}
          onChange={(e) => onChange({ ...input, caseId: e.target.value })}
        >
          <option value="">Escolha uma história</option>
          {config.cases.map((c) => (
            <option key={c.id} value={c.id}>
              {c.title}
            </option>
          ))}
        </select>
        {story ? (
          <blockquote id={ids.storyText} className="mt-2 rounded-md bg-slate-50 p-3 whitespace-pre-line">
            {story.text}
          </blockquote>
        ) : null}
      </div>

      <div>
        <label htmlFor={ids.job} className="font-semibold">
          Vaga fictícia (opcional)
        </label>
        <select
          id={ids.job}
          className={field}
          value={input.jobId}
          aria-describedby={job ? ids.jobText : undefined}
          onChange={(e) => onChange({ ...input, jobId: e.target.value })}
        >
          <option value="">Sem vaga</option>
          {config.jobs.map((j) => (
            <option key={j.id} value={j.id}>
              {j.title}
            </option>
          ))}
        </select>
        {job ? (
          <blockquote id={ids.jobText} className="mt-2 rounded-md bg-slate-50 p-3 whitespace-pre-line">
            {job.text}
          </blockquote>
        ) : null}
      </div>

      <div>
        <label htmlFor={ids.code} className="font-semibold">
          Código de acesso
        </label>
        <p id={ids.codeHint} className="text-sm text-slate-700">
          Peça o código à equipe do LinguaBit.
        </p>
        <input
          id={ids.code}
          type="password"
          autoComplete="off"
          aria-describedby={ids.codeHint}
          className={`${field} sm:w-64`}
          value={input.code}
          onChange={(e) => onChange({ ...input, code: e.target.value })}
        />
      </div>
    </>
  );
}
