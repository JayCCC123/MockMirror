"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { getSession, type Answer, type PracticeSession } from "@/lib/api";
import { QuestionRecorder } from "@/components/QuestionRecorder";
import { ErrorRetry, LoadingSkeleton } from "@/components/StateViews";

export default function SessionPage() {
  const params = useParams<{ id: string }>();
  const sessionId = Number(params.id);

  const [session, setSession] = useState<PracticeSession | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  function load() {
    setLoading(true);
    setError(null);
    getSession(sessionId)
      .then(setSession)
      .catch((err) => setError(err instanceof Error ? err.message : "加载失败,请重试。"))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    // Initial fetch on mount / when navigating between sessions — setState
    // here is intentional, this isn't a derived-state effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (sessionId) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId]);

  function handleAnswered(questionId: number, answer: Answer) {
    setSession((prev) =>
      prev
        ? {
            ...prev,
            questions: prev.questions.map((q) => (q.id === questionId ? { ...q, answer } : q)),
          }
        : prev
    );
  }

  if (loading && !session) return <LoadingSkeleton rows={3} />;
  if (error && !session) return <ErrorRetry message={error} onRetry={load} />;
  if (!session) return null;

  const answeredCount = session.questions.filter((q) => q.answer).length;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">
          {session.candidate_name} 的练习{session.job_title && ` · ${session.job_title}`}
        </h1>
        <p className="text-neutral-400 text-sm mt-1">
          已完成 {answeredCount}/{session.questions.length} 题 ·{" "}
          <Link href="/dashboard" className="underline hover:text-neutral-200">
            查看进步 dashboard
          </Link>
        </p>
      </div>

      {error && <ErrorRetry message={error} onRetry={load} />}

      <div className="space-y-6">
        {session.questions.map((q) => (
          <QuestionRecorder key={q.id} question={q} onAnswered={(a) => handleAnswered(q.id, a)} />
        ))}
      </div>
    </div>
  );
}
