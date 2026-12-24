import { afterEach, expect, it, vi } from "vitest";
import { submitAnswer } from "@/lib/api";

afterEach(() => vi.unstubAllGlobals());

it("keeps the selected filename and type in the multipart upload", async () => {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "pending" }) });
  vi.stubGlobal("fetch", fetchMock);
  const file = new File(["clip"], "practice.wav", { type: "audio/wav" });
  await submitAnswer(7, file);
  const [url, request] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/questions\/7\/answer$/);
  expect(request.body.get("file")).toMatchObject({ name: "practice.wav", type: "audio/wav" });
});
