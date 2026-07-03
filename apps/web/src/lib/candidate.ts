// candidate_email is the preferred identity key across sessions/dashboard/history —
// candidate_name alone collides when two candidates share a name.
export const CANDIDATE_EMAIL_KEY = "mockmirror_candidate_email";

export function getSavedCandidateEmail(): string {
  if (typeof window === "undefined") return "";
  return localStorage.getItem(CANDIDATE_EMAIL_KEY) || "";
}

export function saveCandidateEmail(email: string) {
  if (email) localStorage.setItem(CANDIDATE_EMAIL_KEY, email);
}
