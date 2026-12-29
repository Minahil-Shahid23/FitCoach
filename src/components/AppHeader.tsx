"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import Logo from "@/components/Logo";
import ThemeToggle from "@/components/ThemeToggle";

const TABS = [
  { href: "/setup", label: "Setup" },
  { href: "/workout", label: "Workout" },
  { href: "/chatbot", label: "Coach" },
  { href: "/dashboard", label: "Progress" },
  { href: "/summary", label: "Summary" },
];

export default function AppHeader() {
  const pathname = usePathname();
  // The login screen is a full-bleed page with its own branding.
  if (pathname === "/login" || pathname === "/explore" || pathname === "/") return null;

  return (
    <header className="h-14 w-full border-b border-line bg-card/70 backdrop-blur">
      <div className="flex h-full w-full items-center gap-4 px-5 lg:px-10">
        <Logo />

        <nav
          aria-label="Screens"
          className="ml-auto hidden min-w-0 items-center gap-1 overflow-x-auto md:flex"
        >
          {TABS.map((t) => {
            const active = pathname === t.href;
            return (
              <Link
                key={t.href}
                href={t.href}
                className={`whitespace-nowrap rounded-full px-3 py-1.5 text-xs transition-colors ${
                  active
                    ? "bg-brand font-medium text-white"
                    : "text-muted hover:text-ink"
                }`}
              >
                {t.label}
              </Link>
            );
          })}
        </nav>

        <ThemeToggle className="ml-auto md:ml-0" />
      </div>
    </header>
  );
}
