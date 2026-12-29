// Placeholder for the real backend (FastAPI, planned for FYP-II).
// The screens currently use mock data from ./data.ts.
//
// Expected endpoints (from the SRS):
//   POST /api/auth/login          -> { token }
//   POST /api/sessions            -> start a workout session
//   POST /api/sessions/:id/reps   -> log rep count + form score
//   GET  /api/sessions            -> session history for the dashboard

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) throw new Error(`API error ${res.status}`);
  return res.json() as Promise<T>;
}
