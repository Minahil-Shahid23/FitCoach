import Link from "next/link";

export default function NotFound() {
  return (
    <main className="grid min-h-[70vh] place-items-center px-6 text-center">
      <div>
        <p className="text-5xl font-semibold text-brand">404</p>
        <h1 className="mt-3 text-xl font-semibold">This page doesn&apos;t exist</h1>
        <Link href="/" className="mt-6 inline-block rounded-xl bg-brand px-6 py-3 text-sm font-medium text-white">Go home</Link>
      </div>
    </main>
  );
}
