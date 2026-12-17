import { useEffect, useRef, type ReactNode } from "react";

export const button =
  "inline-flex min-h-11 items-center justify-center rounded-md px-4 py-2 font-semibold focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-800 disabled:cursor-not-allowed disabled:opacity-60";
export const primary = `${button} bg-blue-700 text-white hover:bg-blue-800`;
export const secondary = `${button} border border-slate-500 bg-white text-slate-900 hover:bg-slate-100`;
export const danger = `${button} bg-red-700 text-white hover:bg-red-800`;
export const field =
  "mt-1 block w-full rounded-md border border-slate-500 px-3 py-2 text-base focus-visible:outline-3 focus-visible:outline-offset-1 focus-visible:outline-blue-800";

let pageJustLoaded = true;

/** Heading that receives focus when its step appears, so screen readers announce the change.
 *  Keyed on ``id``: steps render at the same place in the tree, so React reuses this component
 *  instead of mounting a new one, and a mount-only effect would never move focus again. */
export function StepHeading({ children, id }: { children: ReactNode; id: string }) {
  const ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    // Not on the first page load: there the skip link and the menu must come first with Tab.
    if (pageJustLoaded) {
      pageJustLoaded = false;
      return;
    }
    ref.current?.focus();
  }, [id]);
  return (
    <h1 ref={ref} id={id} tabIndex={-1} className="text-2xl font-bold focus:outline-none">
      {children}
    </h1>
  );
}

export function ErrorBox({ message }: { message: string | null }) {
  return (
    <div role="alert" className="empty:hidden">
      {message ? (
        <p className="my-4 rounded-md border-l-4 border-red-700 bg-red-50 p-3 text-red-900">
          {message}
        </p>
      ) : null}
    </div>
  );
}
