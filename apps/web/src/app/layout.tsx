import type { Metadata } from "next";
import Link from "next/link";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "MockMirror — AI 面试复盘教练",
  description: "录下你的 mock interview,AI 告诉你哪句答崩了、为什么、该怎么改",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="zh"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-neutral-950 text-neutral-100">
        <header className="border-b border-neutral-800">
          <div className="mx-auto max-w-5xl px-6 py-4 flex items-center justify-between">
            <Link href="/" className="font-semibold tracking-tight">
              MockMirror
            </Link>
            <nav className="flex gap-6 text-sm text-neutral-400">
              <Link href="/" className="hover:text-neutral-100">
                新建练习
              </Link>
              <Link href="/sessions" className="hover:text-neutral-100">
                练习历史
              </Link>
              <Link href="/dashboard" className="hover:text-neutral-100">
                我的进步
              </Link>
            </nav>
          </div>
        </header>
        <main className="flex-1 mx-auto w-full max-w-5xl px-6 py-10">{children}</main>
      </body>
    </html>
  );
}
