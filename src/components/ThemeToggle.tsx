"use client";

import { useEffect, useState } from "react";
import { Moon, Sun } from "@/components/icons";

const KEY = "fitcoach-theme-v2"; // v2: everyone starts in the light theme

export default function ThemeToggle({ className = "" }: { className?: string }) {
  const [theme, setTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    try {
      const saved = localStorage.getItem(KEY);
      if (saved === "dark" || saved === "light") {
        setTheme(saved);
        document.documentElement.dataset.theme = saved;
      }
    } catch {
      /* storage unavailable: keep the default light theme */
    }
  }, []);

  function toggle() {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(KEY, next);
    } catch {
      /* ignore */
    }
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label="Switch between light and dark theme"
      title={theme === "light" ? "Switch to night mode" : "Switch to light mode"}
      className={`grid h-9 w-9 shrink-0 place-items-center rounded-full border border-line bg-card text-ink shadow-sm hover:bg-inset ${className}`}
    >
      {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
    </button>
  );
}
