"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { listSessions, type SessionSummary } from "@/lib/api";
import { getSavedCandidateEmail, saveCandidateEmail } from "@/lib/candidate";
import { ErrorRetry, LoadingSkeleton } from "@/components/StateViews";

export default function SessionHistoryPage() {
  const [candidateEmail, setCandidateEmail] = useState(() => getSavedCandidateEmail());
  const [sessions, setSessions] = useState<SessionSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (candidateEmail) void load(candidateEmail);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function load(email: string) {
    setLoading(true);
    setError(null);
    try {
      const data = await listSessions({ candidateEmail: email });
      setSessions(data);
      saveCandidateEmail(email);
    } catch (err) {
      setSessions(null);
      setError(err instanceof Error ? err.message : "查询失败,请稍后重试。");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold mb-2">练习历史</h1>
        <p className="text-neutral-400 text-sm mb-4">按邮箱查看你所有的练习记录。</p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (candidateEmail.trim()) void load(candidateEmail.trim());
          }}
          className="flex gap-2 max-w-md"
        >
          <input
            type="email"
            className="flex-1 rounded-md bg-neutral-900 border border-neutral-700 px-3 py-2 text-sm"
            value={candidateEmail}
            onChange={(e) => setCandidateEmail(e.target.value)}
            placeholder="输入你的邮箱"
          />
          <button
            type="submit"
            disabled={loading}
            className="rounded-md bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-4 py-2 text-sm font-medium"
          >
            查询
          </button>
        </form>
      </div>

      {loading && !sessions && <LoadingSkeleton rows={3} />}

      {error && <ErrorRetry message={error} onRetry={() => candidateEmail.trim() && void load(candidateEmail.trim())} />}

      {sessions && sessions.length === 0 && (
        <p className="text-neutral-400 text-sm">
          还没有练习记录,去{" "}
          <Link href="/" className="underline hover:text-neutral-200">
            创建一次练习
          </Link>
          吧。
        </p>
      )}

      {sessions && sessions.length > 0 && (
        <ul className="space-y-3">
          {sessions.map((s) => (
            <li key={s.id}>
              <Link
                href={`/sessions/${s.id}`}
                className="block rounded-lg border border-neutral-800 p-4 hover:border-neutral-600 transition-colors"
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium">
                    {s.job_title || "未指定岗位"}
                    <span className="text-neutral-500 font-normal ml-2">
                      {new Date(s.created_at).toLocaleString()}
                    </span>
                  </span>
                  {s.avg_star_total !== null && (
                    <span className="text-sm text-neutral-400">平均 STAR {s.avg_star_total.toFixed(0)}/100</span>
                  )}
                </div>
                <p className="text-sm text-neutral-500 mt-1">
                  已完成 {s.answered_count}/{s.question_count} 题
                </p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
