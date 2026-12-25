"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { authenticate, currentAccount, logout, type Account } from "@/lib/api";

export function AccountGate({ children }: { children: ReactNode }) {
  const channel = useRef<BroadcastChannel | null>(null);
  const [account, setAccount] = useState<Account | null>();
  const [error, setError] = useState("");
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    let active = true;
    currentAccount()
      .then((user) => { if (active) setAccount(user); })
      .catch(() => { if (active) setError("无法连接到服务器。"); });

    function expire() {
      setAccount(null);
      setError("登录已过期，请重新登录。");
    }
    // Drop any previous account's page state on logout, tab changes or history restore.
    function restore(event: PageTransitionEvent) {
      if (event.persisted) window.location.reload();
    }
    channel.current = typeof BroadcastChannel !== "undefined" ? new BroadcastChannel("mockmirror:auth") : null;
    if (channel.current) channel.current.onmessage = () => window.location.replace("/");
    window.addEventListener("pageshow", restore);
    window.addEventListener("mockmirror:expired", expire);
    return () => {
      active = false;
      channel.current?.close();
      window.removeEventListener("pageshow", restore);
      window.removeEventListener("mockmirror:expired", expire);
    };
  }, []);

  async function signOut() {
    setLeaving(true);
    try {
      await logout();
      setAccount(null);
      channel.current?.postMessage("changed");
      window.location.replace("/");
    } catch {
      setError("退出失败，请检查网络后重试。");
      setLeaving(false);
    }
  }

  return (
    <>
      <header className="border-b border-neutral-800">
        <div className="mx-auto max-w-5xl px-6 py-4 flex flex-wrap gap-4 items-center justify-between">
          <Link href="/" className="flex gap-2 items-center font-semibold tracking-tight">
            <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"
              className="rounded-md bg-blue-600" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M5 10v4m3.5-7v10M12 4v16m3.5-12v8M19 10v4" />
            </svg>
            MockMirror
          </Link>
          {account && (
            <>
              <nav className="flex gap-5 text-sm text-neutral-300 order-last sm:order-none">
                <Link href="/" className="hover:text-white">新建练习</Link>
                <Link href="/sessions" className="hover:text-white">练习历史</Link>
                <Link href="/dashboard" className="hover:text-white">我的进步</Link>
              </nav>
              <div className="flex items-center gap-3 text-sm">
                <span className="max-w-40 truncate text-neutral-400" title={account.email}>{account.email}</span>
                <button onClick={signOut} disabled={leaving} className="hover:underline">退出登录</button>
              </div>
            </>
          )}
        </div>
      </header>
      <main className="flex-1 mx-auto w-full max-w-5xl px-6 py-10">
        {error && <p role="alert" className="text-center text-sm text-red-400 mb-4">{error}</p>}
        {account === undefined ? (
          <div className="text-center text-sm text-neutral-400">
            {error ? <button onClick={() => window.location.reload()}>重试</button> : "正在检查登录状态…"}
          </div>
        ) : account ? (
          <div key={account.email}>{children}</div>
        ) : (
          <LoginForm onSuccess={(user) => {
            setError("");
            setAccount(user);
            channel.current?.postMessage("changed");
          }} />
        )}
      </main>
    </>
  );
}

function LoginForm({ onSuccess }: { onSuccess: (user: Account) => void }) {
  const [registering, setRegistering] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const user = await authenticate(
        registering ? "register" : "login", String(fields.get("email")).trim(), String(fields.get("password")),
      );
      onSuccess(user);
    } catch (err) {
      setError(err instanceof Error && !(err instanceof TypeError) ? err.message : "无法连接到服务器，请稍后重试。");
    } finally {
      setBusy(false);
    }
  }

  const field = "mt-2 w-full rounded-lg border border-neutral-700 bg-neutral-950 px-3 py-2.5 outline-none focus:border-blue-400";
  return (
    <section className="mx-auto mt-6 sm:mt-14 max-w-sm rounded-2xl border border-neutral-800 bg-neutral-900 p-6 sm:p-8">
      <h1 className="text-2xl font-semibold">{registering ? "创建账号" : "登录 MockMirror"}</h1>
      <p className="mt-2 text-sm leading-6 text-neutral-400">
        {registering ? "保存每次面试的录音、反馈和进步记录。" : "继续你的模拟面试，查看练习报告。"}
      </p>
      <form onSubmit={submit} className="mt-7 space-y-5 text-sm">
        <label className="block">邮箱
          <input required name="email" type="email" autoComplete="username" maxLength={254}
            placeholder="you@example.com" className={field} />
        </label>
        <label className="block">密码
          <input key={String(registering)} required name="password" type="password" maxLength={128}
            minLength={registering ? 12 : 1} autoComplete={registering ? "new-password" : "current-password"}
            className={field} aria-describedby={registering ? "password-hint" : undefined} />
        </label>
        {registering && <p id="password-hint" className="text-xs text-neutral-400">请使用 12 到 128 个字符。</p>}
        {error && <p role="alert" className="text-red-400">{error}</p>}
        <button disabled={busy} className="w-full rounded-lg bg-blue-600 hover:bg-blue-500 py-2.5 font-medium disabled:opacity-50">
          {busy ? "请稍候…" : registering ? "注册并登录" : "登录"}
        </button>
      </form>
      <div className="mt-6 text-center text-sm text-neutral-400">
        {registering ? "已有账号？" : "第一次使用？"}
        <button disabled={busy} onClick={() => { setRegistering(!registering); setError(""); }}
          className="ml-1 text-blue-400 hover:underline">{registering ? "返回登录" : "创建账号"}</button>
      </div>
    </section>
  );
}
