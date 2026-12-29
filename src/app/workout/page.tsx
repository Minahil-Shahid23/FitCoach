import { Suspense } from "react";
import WorkoutClient from "./WorkoutClient";

export default function WorkoutPage() {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-muted">Loading workout…</p>}>
      <WorkoutClient />
    </Suspense>
  );
}
