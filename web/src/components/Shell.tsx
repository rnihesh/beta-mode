import Link from "next/link";
import type { ReactNode } from "react";
import { ThemeButton } from "./ThemeButton";

export function Shell({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  const width = wide ? "max-w-6xl" : "max-w-3xl";
  return (
    <>
      <header className={`mx-auto flex ${width} items-center justify-between gap-4 px-5 py-4`}>
        <Link href="/" className="font-sign text-2xl">Beta Mode</Link>
        <nav className="flex items-center gap-5 text-base">
          <Link className="hover:underline" href="/try">Try it</Link>
          <Link className="hover:underline" href="/results">Results</Link>
          <Link className="hover:underline" href="/privacy">Privacy</Link>
          <Link className="hover:underline" href="/family">Sign in</Link>
          <ThemeButton />
        </nav>
      </header>
      <main className={`mx-auto ${width} px-5 pb-20`}>{children}</main>
    </>
  );
}

export function Problem({ children }: { children: ReactNode }) {
  return <p role="alert" className="border-l-4 border-red bg-soft px-4 py-3">{children}</p>;
}
