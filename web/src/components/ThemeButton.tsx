"use client";

export function ThemeButton() {
  function flip() {
    const root = document.documentElement;
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try {
      localStorage.setItem("theme", root.dataset.theme);
    } catch {
      // Private windows may refuse storage. The change still lasts until the page closes.
    }
  }
  const icon = { viewBox: "0 0 24 24", width: 20, height: 20, fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;
  return (
    <button type="button" onClick={flip} aria-label="Switch between light and dark" title="Switch between light and dark" className="grid size-11 place-items-center rounded-md hover:bg-soft">
      <svg {...icon} className="in-data-[theme=dark]:hidden" aria-hidden><path d="M20 14.5A8.5 8.5 0 0 1 9.500 4 8.500 8.500 0 1 0 20 14.500z" /></svg>
      <svg {...icon} className="hidden in-data-[theme=dark]:block" aria-hidden><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.900 4.900l1.400 1.400M17.700 17.700l1.400 1.400M2 12h2M20 12h2M4.900 19.100l1.400-1.400M17.700 6.300l1.400-1.400" /></svg>
    </button>
  );
}
