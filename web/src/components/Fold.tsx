import type { ReactNode } from "react";

export function Chevron() {
  return (
    <svg className="chevron text-quiet" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="m6 9 6 6 6-6" />
    </svg>
  );
}

/** Something that opens and closes, with an arrow that says which. */
export function Fold({ title, children, open = false }: { title: ReactNode; children: ReactNode; open?: boolean }) {
  return (
    <details open={open}>
      <summary className="row min-h-12 justify-between px-2 py-2"><span className="min-w-0 flex-1">{title}</span><Chevron /></summary>
      <div className="px-2 pt-2 pb-4">{children}</div>
    </details>
  );
}
