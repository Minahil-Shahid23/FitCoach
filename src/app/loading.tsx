export default function Loading() {
  return (
    <div role="status" className="grid min-h-[60vh] place-items-center">
      <span className="h-10 w-10 animate-spin rounded-full border-4 border-line border-t-brand" />
      <span className="sr-only">Loading</span>
    </div>
  );
}
