import { afterEach, expect, it, vi } from "vitest";
import { authenticate, currentAccount, getSession, logout, submitAnswer } from "@/lib/api";

afterEach(() => vi.unstubAllGlobals());

it("keeps the selected filename and type in the multipart upload", async () => {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "pending" }) });
  vi.stubGlobal("fetch", fetchMock);
  const file = new File(["clip"], "practice.wav", { type: "audio/wav" });
  await submitAnswer(7, file);
  const [url, request] = fetchMock.mock.calls[0];
  expect(request.credentials).toBe("include");
  expect(request.headers.get("X-MockMirror")).toBe("1");
  expect(request.headers.has("Content-Type")).toBe(false);
  expect(url).toMatch(/\/questions\/7\/answer$/);
  expect(request.body.get("file")).toMatchObject({ name: "practice.wav", type: "audio/wav" });
});

it("sends cookie credentials and handles logout without parsing an empty body", async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(Response.json({ email: "demo@example.com" }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetchMock);
  await authenticate("login", "demo@example.com", "only-for-this-test");
  await logout();
  for (const [, init] of fetchMock.mock.calls) {
    expect(init.credentials).toBe("include");
    expect(init.headers.get("X-MockMirror")).toBe("1");
  }
});

it("treats an anonymous session check as signed out and signals expiry on private requests", async () => {
  const expired = vi.fn();
  window.addEventListener("mockmirror:expired", expired);
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ detail: "请先登录。" }, { status: 401 })));
  try {
    expect(await currentAccount()).toBeNull();
    expect(expired).not.toHaveBeenCalled();
    await expect(getSession(7)).rejects.toThrow("请先登录。");
    expect(expired).toHaveBeenCalledOnce();
  } finally {
    window.removeEventListener("mockmirror:expired", expired);
  }
});
