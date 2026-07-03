const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export interface Evaluation {
  star_situation: number;
  star_task: number;
  star_action: number;
  star_result: number;
  star_total: number;
  structure_score: number;
  jd_match_score: number;
  summary: string;
  rewrite_suggestion: string;
  model_name: string;
}

export interface Answer {
  id: number;
  transcript: string;
  duration_sec: number;
  words_per_minute: number;
  filler_word_count: number;
  filler_words: Record<string, number>;
  pause_count: number;
  pause_total_sec: number;
  created_at: string;
  evaluation: Evaluation | null;
}

export interface Question {
  id: number;
  order_index: number;
  text: string;
  source: string;
  answer: Answer | null;
}

export interface PracticeSession {
  id: number;
  candidate_name: string;
  job_title: string;
  jd_text: string;
  created_at: string;
  questions: Question[];
}

export interface SessionSummary {
  id: number;
  candidate_name: string;
  job_title: string;
  created_at: string;
  question_count: number;
  answered_count: number;
  avg_star_total: number | null;
}

export interface DashboardPoint {
  session_id: number;
  created_at: string;
  avg_star_total: number;
  avg_structure_score: number;
  avg_jd_match_score: number;
  avg_words_per_minute: number;
  avg_filler_rate: number;
  avg_pause_total_sec: number;
}

export interface Dashboard {
  candidate_name: string;
  points: DashboardPoint[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export function createSession(payload: {
  candidate_name: string;
  job_title?: string;
  jd_text?: string;
  questions?: string[];
}): Promise<PracticeSession> {
  return request("/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getSession(id: number): Promise<PracticeSession> {
  return request(`/sessions/${id}`);
}

export function listSessions(candidateName?: string): Promise<SessionSummary[]> {
  const qs = candidateName ? `?candidate_name=${encodeURIComponent(candidateName)}` : "";
  return request(`/sessions${qs}`);
}

export function submitAnswer(questionId: number, audioBlob: Blob): Promise<Answer> {
  const form = new FormData();
  form.append("file", audioBlob, "answer.webm");
  return request(`/questions/${questionId}/answer`, {
    method: "POST",
    body: form,
  });
}

export function getDashboard(candidateName: string): Promise<Dashboard> {
  return request(`/dashboard?candidate_name=${encodeURIComponent(candidateName)}`);
}
