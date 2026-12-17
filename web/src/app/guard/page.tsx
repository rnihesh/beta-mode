"use client";

import { ParentScreen } from "@/components/ParentScreen";
import { ThemeButton } from "@/components/ThemeButton";
import { useKey } from "@/lib/use-link";

export default function Page() {
  const key = useKey();
  return (
    <main className="mx-auto max-w-3xl px-5 pb-10">
      <header className="flex items-center justify-between py-3"><span className="font-sign text-2xl">Beta Mode</span><ThemeButton /></header>
      {key !== null && <ParentScreen token={key} />}
    </main>
  );
}
