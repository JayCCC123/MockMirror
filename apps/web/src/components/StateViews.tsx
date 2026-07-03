export function LoadingSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-4 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-20 rounded-lg bg-neutral-900 border border-neutral-800" />
      ))}
    </div>
  );
}

export function ErrorRetry({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="rounded-lg border border-red-900/50 bg-red-950/30 p-4 flex items-center justify-between gap-4">
      <p className="text-red-400 text-sm">{message}</p>
      <button
        onClick={onRetry}
        className="shrink-0 rounded-md bg-red-600 hover:bg-red-500 px-3 py-1.5 text-sm font-medium"
      >
        重试
      </button>
    </div>
  );
}
