"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createSession } from "@/lib/api";
import { getSavedCandidateEmail, saveCandidateEmail } from "@/lib/candidate";

export default function NewSessionPage() {
  const router = useRouter();
  const [candidateName, setCandidateName] = useState("");
  const [candidateEmail, setCandidateEmail] = useState(() => getSavedCandidateEmail());
  const [jobTitle, setJobTitle] = useState("");
  const [jdText, setJdText] = useState("");
  const [questionsText, setQuestionsText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!candidateName.trim()) {
      setError("请填写你的名字。");
      return;
    }
    if (!candidateEmail.trim()) {
      setError("请填写邮箱,用于区分同名候选人、追踪你的进步曲线。");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const questions = questionsText
        .split("\n")
        .map((q) => q.trim())
        .filter(Boolean);
      const session = await createSession({
        candidate_name: candidateName.trim(),
        candidate_email: candidateEmail.trim(),
        job_title: jobTitle.trim(),
        jd_text: jdText.trim(),
        questions,
      });
      saveCandidateEmail(candidateEmail.trim());
      router.push(`/sessions/${session.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建练习失败,请稍后重试。");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-semibold mb-2">开始一次 mock interview 练习</h1>
      <p className="text-neutral-400 mb-8">
        逐题录音回答,AI 会给出 STAR 完整度、结构清晰度、JD 匹配度打分,以及具体改写建议。
      </p>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-1">你的名字 *</label>
            <input
              className="w-full rounded-md bg-neutral-900 border border-neutral-700 px-3 py-2"
              value={candidateName}
              onChange={(e) => setCandidateName(e.target.value)}
              placeholder="小明"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">邮箱 *</label>
            <input
              type="email"
              className="w-full rounded-md bg-neutral-900 border border-neutral-700 px-3 py-2"
              value={candidateEmail}
              onChange={(e) => setCandidateEmail(e.target.value)}
              placeholder="用于区分同名候选人、追踪进步曲线"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium mb-1">目标岗位(可选)</label>
          <input
            className="w-full rounded-md bg-neutral-900 border border-neutral-700 px-3 py-2"
            value={jobTitle}
            onChange={(e) => setJobTitle(e.target.value)}
            placeholder="例如:Backend Engineer"
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-1">JD 文本(可选)</label>
          <textarea
            className="w-full rounded-md bg-neutral-900 border border-neutral-700 px-3 py-2 h-28"
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            placeholder="粘贴职位描述,AI 评估时会对照 JD 打匹配度分"
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-1">
            自定义问题(可选,每行一题;留空则 AI 自动生成 5 题)
          </label>
          <textarea
            className="w-full rounded-md bg-neutral-900 border border-neutral-700 px-3 py-2 h-28"
            value={questionsText}
            onChange={(e) => setQuestionsText(e.target.value)}
            placeholder={"请介绍一下你自己\n说一个你遇到过的最有挑战性的技术问题"}
          />
        </div>

        {error && <p className="text-red-400 text-sm">{error}</p>}

        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-5 py-2 font-medium"
        >
          {submitting ? "创建中…" : "创建练习"}
        </button>
      </form>
    </div>
  );
}
