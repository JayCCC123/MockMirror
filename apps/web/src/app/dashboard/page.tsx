"use client";

import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getDashboard, type Dashboard } from "@/lib/api";
import { getSavedCandidateEmail, saveCandidateEmail } from "@/lib/candidate";
import { ErrorRetry, LoadingSkeleton } from "@/components/StateViews";

export default function DashboardPage() {
  const [candidateEmail, setCandidateEmail] = useState(() => getSavedCandidateEmail());
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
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
      const data = await getDashboard({ candidateEmail: email });
      setDashboard(data);
      saveCandidateEmail(email);
    } catch (err) {
      setDashboard(null);
      setError(err instanceof Error ? err.message : "未找到该用户的练习记录。");
    } finally {
      setLoading(false);
    }
  }

  const chartData = dashboard?.points.map((p, i) => ({
    name: `第${i + 1}次`,
    date: new Date(p.created_at).toLocaleDateString(),
    STAR: p.avg_star_total,
    结构清晰度: p.avg_structure_score,
    JD匹配度: p.avg_jd_match_score,
    语速: p.avg_words_per_minute,
    填充词率: p.avg_filler_rate,
  }));

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold mb-2">进步追踪</h1>
        <p className="text-neutral-400 text-sm mb-4">多次练习的纵向对比,看看哪些指标在变好。</p>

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

      {loading && !dashboard && <LoadingSkeleton rows={2} />}

      {error && <ErrorRetry message={error} onRetry={() => candidateEmail.trim() && void load(candidateEmail.trim())} />}

      {chartData && chartData.length > 0 && (
        <div className="space-y-10">
          <ChartCard title="评估分数趋势(0-100)">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#404040" />
              <XAxis dataKey="name" stroke="#a3a3a3" fontSize={12} />
              <YAxis domain={[0, 100]} stroke="#a3a3a3" fontSize={12} />
              <Tooltip contentStyle={{ background: "#171717", border: "1px solid #404040" }} />
              <Legend />
              <Line type="monotone" dataKey="STAR" stroke="#3b82f6" strokeWidth={2} />
              <Line type="monotone" dataKey="结构清晰度" stroke="#10b981" strokeWidth={2} />
              <Line type="monotone" dataKey="JD匹配度" stroke="#f59e0b" strokeWidth={2} />
            </LineChart>
          </ChartCard>

          <ChartCard title="表达指标趋势">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#404040" />
              <XAxis dataKey="name" stroke="#a3a3a3" fontSize={12} />
              <YAxis stroke="#a3a3a3" fontSize={12} />
              <Tooltip contentStyle={{ background: "#171717", border: "1px solid #404040" }} />
              <Legend />
              <Line type="monotone" dataKey="语速" stroke="#8b5cf6" strokeWidth={2} />
              <Line type="monotone" dataKey="填充词率" stroke="#ef4444" strokeWidth={2} />
            </LineChart>
          </ChartCard>
        </div>
      )}

      {dashboard && chartData?.length === 0 && (
        <p className="text-neutral-400 text-sm">还没有已评估的练习记录,先去完成一次练习吧。</p>
      )}
    </div>
  );
}

function ChartCard({ title, children }: { title: string; children: React.ReactElement }) {
  return (
    <div className="rounded-lg border border-neutral-800 p-5">
      <h2 className="text-sm font-medium text-neutral-300 mb-4">{title}</h2>
      <ResponsiveContainer width="100%" height={280}>
        {children}
      </ResponsiveContainer>
    </div>
  );
}
