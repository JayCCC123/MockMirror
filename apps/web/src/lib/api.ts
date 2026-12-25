const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8010";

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
  weak_sentence: string;
  model_name: string;
}

export type AnswerStatus = "pending" | "processing" | "done" | "failed";

export interface Answer {
  id: number;
  status: AnswerStatus;
  error_message: string;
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
  candidate_email: string;
  job_title: string;
  jd_text: string;
  created_at: string;
  questions: Question[];
}

export interface SessionSummary {
  id: number;
  candidate_name: string;
  candidate_email: string;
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

class ApiError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.method === "POST") headers.set("X-MockMirror", "1");
  const res = await fetch(`${API_BASE}${path}`, {
    ...init, headers, credentials: "include", cache: "no-store",
  });
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/auth/")) {
      window.dispatchEvent(new Event("mockmirror:expired"));
    }
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // non-JSON error body, fall back to statusText
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export interface Account {
  email: string;
}

export async function currentAccount(): Promise<Account | null> {
  try {
    return await request<Account>("/auth/me");
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) return null;
    throw err;
  }
}

export function authenticate(mode: "login" | "register", email: string, password: string) {
  return request<Account>(`/auth/${mode}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

export function logout() {
  return request<void>("/auth/logout", { method: "POST" });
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

export function listSessions(): Promise<SessionSummary[]> {
  return request("/sessions");
}

export function submitAnswer(questionId: number, file: File): Promise<Answer> {
  const form = new FormData();
  form.append("file", file);
  return request(`/questions/${questionId}/answer`, {
    method: "POST",
    body: form,
  });
}

export function getAnswer(questionId: number): Promise<Answer> {
  return request(`/questions/${questionId}/answer`);
}

export function getAudioUrl(answerId: number): string {
  return `${API_BASE}/answers/${answerId}/audio`;
}

export function getDashboard(): Promise<Dashboard> {
  return request("/dashboard");
}
