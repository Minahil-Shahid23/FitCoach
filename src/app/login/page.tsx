"use client";

import Logo from "@/components/Logo";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { Lock, Mail } from "@/components/icons";
import ThemeToggle from "@/components/ThemeToggle";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [reps, setReps] = useState(8);
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState("");

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    setError("");
    // TODO (FYP-II): call POST /api/auth/login via src/lib/api.ts
    router.push("/explore");
  }

  const field =
    "flex items-center gap-3 rounded-xl border border-line bg-[var(--field)] px-4 py-3 text-sm transition focus-within:border-brand focus-within:ring-2 focus-within:ring-brand/20";

  return (
    <main className="full-screen relative grid min-h-screen w-full overflow-hidden md:h-screen md:min-h-[560px] md:grid-cols-[1.15fr_1fr]">
      <ThemeToggle className="absolute right-4 top-4 z-20 md:right-10 md:top-9" />

      {/* Left: brand panel */}
      <section className="relative hidden min-h-0 flex-col px-10 py-5 md:flex xl:px-16">
        <Logo className="" />

        <div className="mt-5 max-w-xl">
          <p className="text-xs font-medium uppercase tracking-[0.2em] text-brand">
            Your AI movement coach
          </p>
          <h1 className="font-display mt-3 text-4xl font-semibold leading-[1.12] xl:text-[3.6rem]">
            Every great lift starts with <span className="text-brand">one rep.</span>
          </h1>
          <p className="mt-4 max-w-md text-base leading-relaxed text-muted">
            Log in and keep improving, with feedback on every joint, every rep.
          </p>
        </div>

        {/* illustration */}
        <div
          className="relative mt-2 min-h-[240px] max-w-2xl flex-1 transition-transform duration-200 ease-out"
          onPointerMove={(e) => {
            const r = e.currentTarget.getBoundingClientRect();
            const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
            e.currentTarget.style.transform = `perspective(900px) rotateY(${x * 14}deg) rotateX(${y * -12}deg)`;
          }}
          onPointerLeave={(e) => (e.currentTarget.style.transform = "")}
        >
          <div className="absolute bottom-0 left-2 aspect-square h-full rounded-full border border-brand/10 bg-white/25 dark:bg-white/10" />
          <SquatFigure className="absolute bottom-0 left-6 h-full origin-bottom transition-transform duration-300 hover:scale-105" />

          <div className="absolute right-4 top-[2%] translate-x-10 w-64 rounded-2xl bg-card px-5 py-4 shadow-lg transition hover:scale-110 hover:shadow-2xl">
            <p className="flex items-baseline justify-between text-[11px] text-muted">
              Form score <span className="font-display text-3xl font-semibold text-ink">92</span>
            </p>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-inset">
              <div className="h-full w-[92%] rounded-full bg-brand" />
            </div>
          </div>

          <button type="button" onClick={() => setReps((r) => (r >= 10 ? 0 : r + 1))} className="absolute right-12 top-[36%] translate-x-10 w-72 rounded-2xl bg-card px-5 py-4 text-left shadow-lg transition hover:scale-110 hover:shadow-2xl active:scale-100">
            <span className="flex items-baseline justify-between text-xs text-muted">
              Reps today (tap to count)
              <span className="font-display text-3xl font-semibold text-ink">
                {reps}<span className="text-sm font-normal text-muted">/10</span>
              </span>
            </span>
            <span className="mt-3 flex gap-1">
              {Array.from({ length: 10 }, (_, i) => (
                <span key={i} className={`h-2 flex-1 rounded-full transition-colors ${i < reps ? "bg-brand" : "bg-inset"}`} />
              ))}
            </span>
          </button>

          <div className="absolute bottom-0 right-4 flex w-72 translate-x-10 items-center gap-3 rounded-2xl bg-card p-4 shadow-lg transition hover:scale-110 hover:shadow-2xl">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-mint text-mint-ink">✓</span>
            <p className="text-sm leading-snug">
              <span className="font-semibold">Keep knees out.</span>
              <br />
              <span className="text-muted">Great depth!</span>
            </p>
          </div>
        </div>

      </section>

      {/* Right: form card, tall and close to the screen edges */}
      <section className="relative z-10 flex min-h-screen items-stretch p-4 md:min-h-0 md:p-5 xl:p-7">
        <div className="soft-shadow fade-up flex w-full flex-col justify-center rounded-2xl bg-card px-7 py-5 sm:px-12 xl:px-16">
          <div className="mx-auto w-full max-w-lg">
            <Logo className="mb-6  md:hidden" />

            <p className="text-center text-[11px] font-medium uppercase tracking-[0.2em] text-brand">
              Welcome back
            </p>
            <h2 className="font-display mt-2 text-center text-[2.1rem] font-semibold">Log in to your account</h2>
            <p className="mt-1.5 text-center text-sm text-muted">Pick up where your last session ended.</p>

            <form onSubmit={onSubmit} className="mt-5 space-y-3" noValidate>
              <div>
                <label htmlFor="email" className="mb-1.5 block text-xs font-medium">Email address</label>
                <div className={field}>
                  <Mail size={16} className="text-muted" />
                  <input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                    placeholder="Enter your email" autoComplete="email"
                    className="w-full bg-transparent outline-none placeholder:text-muted" />
                </div>
              </div>
              <div>
                <label htmlFor="password" className="mb-1.5 block text-xs font-medium">Password</label>
                <div className={field}>
                  <Lock size={16} className="text-muted" />
                  <input id="password" type={show ? "text" : "password"} value={password}
                    onChange={(e) => setPassword(e.target.value)} placeholder="Enter your password"
                    autoComplete="current-password"
                    className="w-full bg-transparent outline-none placeholder:text-muted" />
                  <button type="button" onClick={() => setShow((v) => !v)}
                    aria-label={show ? "Hide password" : "Show password"} className="text-muted hover:text-ink">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                      <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" />
                      <circle cx="12" cy="12" r="3" />
                      {show && <path d="M3 3l18 18" />}
                    </svg>
                  </button>
                </div>
              </div>

              <div className="flex items-center justify-between text-xs">
                <label className="flex cursor-pointer items-center gap-2">
                  <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)}
                    className="h-4 w-4 accent-[#1d6e4f]" />
                  Remember me
                </label>
                <button type="button" className="font-semibold text-brand">Forgot password?</button>
              </div>

              {error && <p role="alert" className="text-xs text-[#c4521a]">{error}</p>}

              <button type="submit"
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand py-3 text-sm font-medium text-white shadow-lg transition hover:opacity-90">
                Log in <span aria-hidden>→</span>
              </button>
            </form>

            <div className="my-4 flex items-center gap-3 text-[11px] text-muted">
              <span className="h-px flex-1 bg-line" /> OR <span className="h-px flex-1 bg-line" />
            </div>

            <button type="button"
              className="flex w-full items-center justify-center gap-3 rounded-xl border border-line bg-[var(--field)] py-2.5 text-sm font-medium transition hover:bg-inset">
              <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden>
                <path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5a5.6 5.6 0 0 1-2.4 3.7v3h3.9c2.3-2.1 3.5-5.2 3.5-8.9Z" />
                <path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-2.9l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.1 0-5.8-2.1-6.7-5H1.3v3.1A12 12 0 0 0 12 24Z" />
                <path fill="#FBBC05" d="M5.3 14.3a7.2 7.2 0 0 1 0-4.6V6.6H1.3a12 12 0 0 0 0 10.8l4-3.1Z" />
                <path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4A12 12 0 0 0 1.3 6.6l4 3.1c.9-2.8 3.6-4.9 6.7-4.9Z" />
              </svg>
              Continue with Google
            </button>

            <p className="mt-5 text-center text-xs text-muted">
              Don&apos;t have an account?{" "}
              <button type="button" className="font-semibold text-brand">Sign up</button>
            </p>
            <p className="mt-3 text-center text-[10px] leading-relaxed text-muted">
              Webcam access is needed to start a session. Video stays on your device and is never uploaded.
            </p>
          </div>
        </div>
      </section>
    </main>
  );
}

/** Side-view squat with the knee angle, as in the Figma login. */
function SquatFigure({ className }: { className?: string }) {
  const bone = "#1d6e4f";
  const joints: [number, number][] = [
    [95, 62], [60, 140], [130, 145], [132, 225], [128, 80], [160, 82],
  ];
  return (
    <svg viewBox="0 0 220 250" className={className} role="img" aria-label="Squat with a 94 degree knee angle">
      <ellipse cx="120" cy="238" rx="70" ry="7" fill="currentColor" className="text-brand/15" />
      <g stroke={bone} strokeWidth="4" strokeLinecap="round" fill="none">
        <path d="M95 44V62" />
        <path d="M95 62L60 140L130 145L132 225L158 228" />
        <path d="M95 62L128 80L160 82" />
      </g>
      <circle cx="95" cy="30" r="14" fill="none" stroke={bone} strokeWidth="4" />
      <path d="M130 145L108 143A22 22 0 0 0 130.5 167Z" fill="#ec8a4b" fillOpacity=".3" stroke="#ec8a4b" strokeWidth="1.5" />
      {joints.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r="5.5" fill="#2b9a6e" stroke="var(--card)" strokeWidth="2" />
      ))}
      <g transform="translate(46 168)">
        <rect width="44" height="20" rx="10" fill="var(--card)" />
        <text x="22" y="14" textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--ink)">94°</text>
      </g>
    </svg>
  );
}
