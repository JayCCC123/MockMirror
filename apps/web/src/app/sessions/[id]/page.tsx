"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { getSession, type Answer, type PracticeSession } from "@/lib/api";
import { QuestionRecorder } from "@/components/QuestionRecorder";

export default function SessionPage() {
  const params = useParams<{ id: string }>();
  const sessionId = Number(params.id);

  const [session, setSession] = useState<PracticeSession | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getSession(sessionId)
      .then(setSession)
      .catch((err) => setError(err instanceof Error ? err.message : "加载失败"));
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

  if (error) return <p className="text-red-400">{error}</p>;
  if (!session) return <p className="text-neutral-400">加载中…</p>;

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

      <div className="space-y-6">
        {session.questions.map((q) => (
          <QuestionRecorder key={q.id} question={q} onAnswered={(a) => handleAnswered(q.id, a)} />
        ))}
      </div>
    </div>
  );
}
