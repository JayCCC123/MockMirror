"use client";

import { useEffect, useRef, useState } from "react";
import { getAnswer, getAudioUrl, submitAnswer, type Answer, type Question } from "@/lib/api";
import { ScoreBar } from "@/components/ScoreBar";

const POLL_INTERVAL_MS = 1500;
const RECORDING_EXTENSIONS: Record<string, string> = {
  "audio/webm": "webm",
  "video/webm": "webm",
  "audio/mp4": "m4a",
  "video/mp4": "mp4",
  "audio/ogg": "ogg",
  "audio/wav": "wav",
  "audio/mpeg": "mp3",
};

function releaseMicrophone(recorder: MediaRecorder) {
  recorder.onstop = null;
  recorder.ondataavailable = null;
  recorder.onerror = null;
  if (recorder.state !== "inactive") recorder.stop();
  recorder.stream.getTracks().forEach((track) => track.stop());
}

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function QuestionRecorder({
  question,
  onAnswered,
}: {
  question: Question;
  onAnswered: (answer: Answer) => void;
}) {
  const [recording, setRecording] = useState(false);
  const [requestingMic, setRequestingMic] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const cancelledRef = useRef(false);

  const answer = question.answer;
  const isProcessing = answer?.status === "pending" || answer?.status === "processing";

  useEffect(() => {
    cancelledRef.current = false;
    // Resume polling if the page was reloaded while a previous submission
    // was still being analyzed in the background.
    if (isProcessing) void pollUntilDone();
    return () => {
      cancelledRef.current = true;
      if (mediaRecorderRef.current) {
        releaseMicrophone(mediaRecorderRef.current);
        mediaRecorderRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [question.id]);

  async function startRecording() {
    setError(null);
    setRequestingMic(true);
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (cancelledRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data);
      };
      function finish() {
        releaseMicrophone(recorder);
        mediaRecorderRef.current = null;
        setRecording(false);
      }
      recorder.onerror = () => {
        finish();
        setError("录音失败，请重新录制或上传音频文件。");
      };
      recorder.onstop = () => {
        finish();
        if (!chunks.length) {
          setError("未录到音频，请重新录制。");
          return;
        }
        // The browser chooses the container. Keep codec parameters on the
        // file, but use only the base type to choose its extension.
        const type = chunks[0].type || recorder.mimeType;
        const extension = RECORDING_EXTENSIONS[type.split(";")[0].trim().toLowerCase()];
        if (!extension) {
          setError("不支持此录音格式，请改用音频文件上传。");
          return;
        }
        void upload(new File(chunks, `answer.${extension}`, { type }));
      };
      recorder.start();
      mediaRecorderRef.current = recorder;
      setRecording(true);
    } catch {
      stream?.getTracks().forEach((track) => track.stop());
      setError("无法访问麦克风,请检查浏览器权限,或改用下方文件上传。");
    } finally {
      setRequestingMic(false);
    }
  }

  function stopRecording() {
    const recorder = mediaRecorderRef.current;
    if (recorder?.state === "recording") recorder.stop();
  }

  async function upload(file: File) {
    setUploading(true);
    setError(null);
    try {
      const initial = await submitAnswer(question.id, file);
      onAnswered(initial);
      await pollUntilDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "上传/分析失败,请重试。");
    } finally {
      setUploading(false);
    }
  }

  async function pollUntilDone() {
    while (true) {
      if (cancelledRef.current) return;
      await sleep(POLL_INTERVAL_MS);
      if (cancelledRef.current) return;
      const current = await getAnswer(question.id);
      onAnswered(current);
      if (current.status === "done" || current.status === "failed") return;
    }
  }

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) await upload(file);
    e.target.value = "";
  }

  const evaluation = answer?.evaluation;
  const busy = uploading || isProcessing;

  return (
    <div className="rounded-lg border border-neutral-800 p-5 space-y-4">
      <h3 className="font-medium">{question.text}</h3>

      <div className="flex flex-wrap items-center gap-3">
        {!recording ? (
          <button
            onClick={startRecording}
            disabled={busy || requestingMic}
            className="rounded-md bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-4 py-1.5 text-sm font-medium"
          >
            {busy ? "分析中…" : requestingMic ? "正在连接麦克风…" : answer ? "重新录制" : "开始录音"}
          </button>
        ) : (
          <button
            onClick={stopRecording}
            className="rounded-md bg-red-600 hover:bg-red-500 px-4 py-1.5 text-sm font-medium animate-pulse"
          >
            停止录音
          </button>
        )}

        <label className="text-sm text-neutral-400 cursor-pointer hover:text-neutral-200">
          或上传音频文件
          <input
            type="file"
            accept="audio/*,.webm,.mp4,.m4a"
            className="hidden"
            onChange={handleFileChange}
            disabled={busy || recording || requestingMic}
          />
        </label>

        {busy && <span className="text-xs text-neutral-500 animate-pulse">转写 + 评估中,可能需要几十秒…</span>}
      </div>

      {error && <p className="text-red-400 text-sm">{error}</p>}

      {answer?.status === "failed" && (
        <p className="text-red-400 text-sm">
          分析失败:{answer.error_message || "未知错误"}。可以重新录制再试一次。
        </p>
      )}

      {answer && answer.status === "done" && (
        <div className="pt-4 border-t border-neutral-800 space-y-4">
          <audio controls crossOrigin="use-credentials" src={getAudioUrl(answer.id)} className="w-full h-10" />

          <div>
            <p className="text-xs text-neutral-500 mb-1">
              转写文本{evaluation?.weak_sentence && "(高亮为薄弱句子)"}
            </p>
            <p className="text-sm text-neutral-300 whitespace-pre-wrap">
              {answer.transcript ? (
                <HighlightedTranscript transcript={answer.transcript} weakSentence={evaluation?.weak_sentence} />
              ) : (
                "(暂无转写，请检查录音内容或本地 Whisper 设置)"
              )}
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            <Stat label="时长" value={`${answer.duration_sec.toFixed(1)}s`} />
            <Stat label="语速" value={`${answer.words_per_minute} 词/分`} />
            <Stat label="填充词" value={`${answer.filler_word_count} 次`} />
            <Stat label="停顿" value={`${answer.pause_count} 次 / ${answer.pause_total_sec}s`} />
          </div>

          {evaluation && (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <ScoreBar label="STAR 完整度" value={evaluation.star_total} />
                <ScoreBar label="结构清晰度" value={evaluation.structure_score} />
                <ScoreBar label="JD 匹配度" value={evaluation.jd_match_score} />
              </div>
              <div className="grid grid-cols-4 gap-2 text-xs text-neutral-400">
                <span>S {evaluation.star_situation}/25</span>
                <span>T {evaluation.star_task}/25</span>
                <span>A {evaluation.star_action}/25</span>
                <span>R {evaluation.star_result}/25</span>
              </div>
              {evaluation.summary && (
                <p className="text-sm text-neutral-300">
                  <span className="text-neutral-500">薄弱点: </span>
                  {evaluation.summary}
                </p>
              )}
              {evaluation.rewrite_suggestion && (
                <div className="rounded-md bg-neutral-900 p-3 text-sm">
                  <p className="text-neutral-500 text-xs mb-1">改写建议</p>
                  <p className="text-neutral-200 whitespace-pre-wrap">{evaluation.rewrite_suggestion}</p>
                </div>
              )}
              {evaluation.model_name === "stub" && (
                <p className="text-xs text-amber-500">
                  评估引擎尚未配置 API key,以上为占位结果。
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function HighlightedTranscript({ transcript, weakSentence }: { transcript: string; weakSentence?: string }) {
  if (!weakSentence) return <>{transcript}</>;

  const index = transcript.indexOf(weakSentence);
  if (index === -1) return <>{transcript}</>;

  const before = transcript.slice(0, index);
  const match = transcript.slice(index, index + weakSentence.length);
  const after = transcript.slice(index + weakSentence.length);

  return (
    <>
      {before}
      <mark className="bg-amber-500/30 text-amber-200 rounded px-0.5">{match}</mark>
      {after}
    </>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md bg-neutral-900 px-3 py-2">
      <p className="text-neutral-500 text-xs">{label}</p>
      <p className="font-medium">{value}</p>
    </div>
  );
}
