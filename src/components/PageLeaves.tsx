"use client";

import { usePathname } from "next/navigation";

// leaves from the login page: a two-tone pair on top, one at the bottom left
export default function PageLeaves() {
  const login = usePathname() === "/login";
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <svg viewBox="0 0 140 150" className={`sway absolute top-0 h-56 w-52 ${login ? "left-[41%] hidden md:block" : "-right-6"}`}>
        <path d="M110 0C140 40 130 100 70 150 28 108 36 40 110 0Z" fill="#2f8a62" opacity=".55" />
        <path d="M70 0C104 36 100 96 40 146 4 100 16 34 70 0Z" fill="#1d6e4f" />
      </svg>
      <svg viewBox="0 0 100 160" className="sway absolute -bottom-16 -left-24 h-72 w-48" style={{ animationDelay: "-2.5s" }}>
        <path d="M20 160C-6 110 6 40 70 6 96 60 80 120 20 160Z" fill="#1f7a56" />
      </svg>
    </div>
  );
}
