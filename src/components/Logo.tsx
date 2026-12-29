import Link from "next/link";
import { PersonStanding } from "@/components/icons";

export default function Logo({ className = "" }: { className?: string }) {
  return (
    <Link href="/" aria-label="FitCoach, home page" className={`flex shrink-0 items-center gap-2 ${className}`}>
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-brand text-white">
        <PersonStanding size={18} />
      </span>
      <span className="text-sm font-semibold">FitCoach</span>
    </Link>
  );
}
