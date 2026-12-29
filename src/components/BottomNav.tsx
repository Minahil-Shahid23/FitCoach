"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChartLine, Flame, Home, MessageCircle, Target } from "@/components/icons";

const ITEMS = [
  { href: "/setup", label: "Setup", Icon: Home },
  { href: "/workout", label: "Workout", Icon: Flame },
  { href: "/chatbot", label: "Coach", Icon: MessageCircle, Target },
  { href: "/dashboard", label: "Progress", Icon: ChartLine },
  { href: "/summary", label: "Summary", Icon: Target },
];

export default function BottomNav() {
  const pathname = usePathname();
  if (pathname === "/login" || pathname === "/explore" || pathname === "/") return null;

  return (
    <nav
      aria-label="Main"
      className="md:hidden fixed bottom-5 left-1/2 z-30 flex -translate-x-1/2 items-center gap-1 rounded-full bg-dark p-1.5 shadow-xl ring-1 ring-white/10"
    >
      {ITEMS.map(({ href, label, Icon }) => {
        const active = pathname === href;
        return (
          <Link
            key={href}
            href={href}
            aria-label={label}
            aria-current={active ? "page" : undefined}
            className={`flex h-11 items-center justify-center gap-2 rounded-full text-sm transition-all ${
              active
                ? "bg-white px-5 font-medium text-[#141414]"
                : "w-11 text-white/70 hover:text-white"
            }`}
          >
            <Icon size={18} />
            {active && <span>{label}</span>}
          </Link>
        );
      })}
    </nav>
  );
}
