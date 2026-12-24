import { useState } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi, beforeEach } from "vitest";
import { QuestionRecorder } from "@/components/QuestionRecorder";
import type { Answer, Question } from "@/lib/api";

vi.mock("@/lib/api", () => ({
  submitAnswer: vi.fn(),
  getAnswer: vi.fn(),
  getAudioUrl: (id: number) => `http://test/audio/${id}`,
}));

import { getAnswer, submitAnswer } from "@/lib/api";

const baseQuestion: Question = {
  id: 1,
  order_index: 0,
  text: "Tell me about yourself.",
  source: "user",
  answer: null,
};

function pendingAnswer(overrides: Partial<Answer> = {}): Answer {
  return {
    id: 1,
    status: "pending",
    error_message: "",
    transcript: "",
    duration_sec: 0,
    words_per_minute: 0,
    filler_word_count: 0,
    filler_words: {},
    pause_count: 0,
    pause_total_sec: 0,
    created_at: new Date().toISOString(),
    evaluation: null,
    ...overrides,
  };
}

// Renders QuestionRecorder the way its real parent (session page) does:
// holds the Question in state and feeds onAnswered updates back in as props.
function Harness({ initialQuestion }: { initialQuestion: Question }) {
  const [question, setQuestion] = useState(initialQuestion);
  return (
    <QuestionRecorder
      question={question}
      onAnswered={(answer) => setQuestion((q) => ({ ...q, answer }))}
    />
  );
}

function mockMicrophone(mimeType: string) {
  const stopTrack = vi.fn();
  const stream = { getTracks: () => [{ stop: stopTrack }] };
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: vi.fn().mockResolvedValue(stream) },
  });
  vi.stubGlobal("MediaRecorder", class {
    stream = stream;
    state = "inactive";
    ondataavailable?: (event: { data: Blob }) => void;
    onstop?: () => void;
    start() {
      this.state = "recording";
    }
    stop() {
      this.state = "inactive";
      this.ondataavailable?.({ data: new Blob(["recorded"], { type: mimeType }) });
      this.onstop?.();
    }
  });
  return stopTrack;
}

describe("QuestionRecorder", () => {
  afterEach(() => vi.unstubAllGlobals());

  beforeEach(() => {
    vi.mocked(submitAnswer).mockReset();
    vi.mocked(getAnswer).mockReset();
  });

  it("renders the question text and a record button when there's no answer yet", () => {
    render(<Harness initialQuestion={baseQuestion} />);
    expect(screen.getByText("Tell me about yourself.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "开始录音" })).toBeInTheDocument();
  });

  it.each([
    ["audio/webm;codecs=opus", "answer.webm"],
    ["audio/mp4", "answer.m4a"],
    ["audio/ogg;codecs=opus", "answer.ogg"],
  ])("preserves the browser's %s recording and releases the microphone", async (type, name) => {
    const stopTrack = mockMicrophone(type);
    vi.mocked(submitAnswer).mockResolvedValue(pendingAnswer());
    render(<Harness initialQuestion={baseQuestion} />);
    await userEvent.click(screen.getByRole("button", { name: "开始录音" }));
    expect(document.querySelector('input[type="file"]')).toBeDisabled();
    await userEvent.click(await screen.findByRole("button", { name: "停止录音" }));
    expect(stopTrack).toHaveBeenCalledOnce();
    expect(submitAnswer).toHaveBeenCalledWith(1, expect.objectContaining({ name, type, size: 8 }));
  });

  it("releases the microphone without submitting when leaving during recording", async () => {
    const stopTrack = mockMicrophone("audio/webm");
    const view = render(<Harness initialQuestion={baseQuestion} />);
    await userEvent.click(screen.getByRole("button", { name: "开始录音" }));
    await screen.findByRole("button", { name: "停止录音" });
    view.unmount();
    expect(stopTrack).toHaveBeenCalledOnce();
    expect(submitAnswer).not.toHaveBeenCalled();
  });

  it("uploads a file, polls until done, and renders the evaluation", async () => {
    vi.mocked(submitAnswer).mockResolvedValue(pendingAnswer());
    vi.mocked(getAnswer).mockResolvedValue(
      pendingAnswer({
        status: "done",
        transcript: "I led a project that shipped on time.",
        evaluation: {
          star_situation: 20,
          star_task: 20,
          star_action: 20,
          star_result: 20,
          star_total: 80,
          structure_score: 75,
          jd_match_score: 60,
          summary: "Good structure overall.",
          rewrite_suggestion: "Add a measurable result.",
          weak_sentence: "",
          model_name: "claude-test",
        },
      })
    );

    render(<Harness initialQuestion={baseQuestion} />);

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["fake audio bytes"], "answer.wav", { type: "audio/wav" });
    await userEvent.upload(fileInput, file);

    expect(submitAnswer).toHaveBeenCalledWith(1, file);
    expect(await screen.findByText("分析中…")).toBeInTheDocument();

    await waitFor(() => expect(getAnswer).toHaveBeenCalled(), { timeout: 3000 });
    expect(await screen.findByText(/I led a project that shipped on time\./)).toBeInTheDocument();
    expect(screen.getByText(/Good structure overall\./)).toBeInTheDocument();
  }, 10000);

  it("shows an error message when the pipeline fails", async () => {
    vi.mocked(submitAnswer).mockResolvedValue(pendingAnswer());
    vi.mocked(getAnswer).mockResolvedValue(
      pendingAnswer({ status: "failed", error_message: "Whisper API timed out" })
    );

    render(<Harness initialQuestion={baseQuestion} />);

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["fake audio bytes"], "answer.wav", { type: "audio/wav" });
    await userEvent.upload(fileInput, file);

    expect(await screen.findByText(/分析失败.*Whisper API timed out/, {}, { timeout: 3000 })).toBeInTheDocument();
  }, 10000);

  it("resumes polling on mount when the answer is already pending", async () => {
    vi.mocked(getAnswer).mockResolvedValue(pendingAnswer({ status: "done", transcript: "resumed" }));

    render(<Harness initialQuestion={{ ...baseQuestion, answer: pendingAnswer() }} />);

    await waitFor(() => expect(getAnswer).toHaveBeenCalledWith(1), { timeout: 3000 });
    expect(await screen.findByText("resumed")).toBeInTheDocument();
  }, 10000);
});
