"use client";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="grid min-h-[60vh] place-items-center px-6 text-center">
      <div>
        <h1 className="text-xl font-semibold">Something went wrong</h1>
        <button type="button" onClick={reset} className="mt-6 rounded-xl bg-brand px-6 py-3 text-sm font-medium text-white">Try again</button>
      </div>
    </main>
  );
}
