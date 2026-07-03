import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import DashboardPage from "@/app/dashboard/page";
import type { Dashboard } from "@/lib/api";

vi.mock("@/lib/api", () => ({
  getDashboard: vi.fn(),
}));
vi.mock("@/lib/candidate", () => ({
  getSavedCandidateEmail: () => "",
  saveCandidateEmail: vi.fn(),
}));

import { getDashboard } from "@/lib/api";

function sampleDashboard(): Dashboard {
  return {
    candidate_name: "小明",
    points: [
      {
        session_id: 1,
        created_at: "2026-07-01T00:00:00Z",
        avg_star_total: 60,
        avg_structure_score: 70,
        avg_jd_match_score: 55,
        avg_words_per_minute: 120,
        avg_filler_rate: 4,
        avg_pause_total_sec: 3,
      },
      {
        session_id: 2,
        created_at: "2026-07-02T00:00:00Z",
        avg_star_total: 75,
        avg_structure_score: 80,
        avg_jd_match_score: 65,
        avg_words_per_minute: 130,
        avg_filler_rate: 2,
        avg_pause_total_sec: 2,
      },
    ],
  };
}

async function searchByEmail(email: string) {
  await userEvent.type(screen.getByPlaceholderText("输入你的邮箱"), email);
  await userEvent.click(screen.getByRole("button", { name: "查询" }));
}

describe("DashboardPage", () => {
  beforeEach(() => {
    vi.mocked(getDashboard).mockReset();
  });

  it("renders the query form with no chart initially", () => {
    render(<DashboardPage />);
    expect(screen.getByPlaceholderText("输入你的邮箱")).toBeInTheDocument();
    expect(screen.queryByText("评估分数趋势(0-100)")).not.toBeInTheDocument();
  });

  it("renders both charts once data comes back", async () => {
    vi.mocked(getDashboard).mockResolvedValue(sampleDashboard());
    render(<DashboardPage />);

    await searchByEmail("xiaoming@example.com");

    expect(getDashboard).toHaveBeenCalledWith({ candidateEmail: "xiaoming@example.com" });
    expect(await screen.findByText("评估分数趋势(0-100)")).toBeInTheDocument();
    expect(screen.getByText("表达指标趋势")).toBeInTheDocument();
  });

  it("shows an empty-state message when the candidate has no evaluated answers yet", async () => {
    vi.mocked(getDashboard).mockResolvedValue({ candidate_name: "小明", points: [] });
    render(<DashboardPage />);

    await searchByEmail("xiaoming@example.com");

    expect(await screen.findByText("还没有已评估的练习记录,先去完成一次练习吧。")).toBeInTheDocument();
    expect(screen.queryByText("评估分数趋势(0-100)")).not.toBeInTheDocument();
  });

  it("shows a retry button on error and re-queries on click", async () => {
    vi.mocked(getDashboard).mockRejectedValueOnce(new Error("404 Not Found: no sessions"));
    render(<DashboardPage />);

    await searchByEmail("nobody@example.com");
    expect(await screen.findByText("404 Not Found: no sessions")).toBeInTheDocument();

    vi.mocked(getDashboard).mockResolvedValueOnce(sampleDashboard());
    await userEvent.click(screen.getByRole("button", { name: "重试" }));

    await waitFor(() => expect(getDashboard).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("评估分数趋势(0-100)")).toBeInTheDocument();
  });
});
