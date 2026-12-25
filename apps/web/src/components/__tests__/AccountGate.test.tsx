import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { AccountGate } from "@/components/AccountGate";
import { authenticate, currentAccount } from "@/lib/api";

vi.mock("@/lib/api", () => ({
  authenticate: vi.fn(),
  currentAccount: vi.fn(),
  logout: vi.fn(),
}));

afterEach(() => vi.resetAllMocks());

it("keeps private content hidden on a failed login and shows it after registration", async () => {
  const user = userEvent.setup();
  vi.mocked(currentAccount).mockResolvedValue(null);
  vi.mocked(authenticate).mockRejectedValueOnce(new Error("邮箱或密码错误。"))
    .mockResolvedValueOnce({ email: "demo@example.com" });
  render(<AccountGate>练习内容</AccountGate>);
  expect(screen.queryByText("练习内容")).not.toBeInTheDocument();
  await user.type(await screen.findByLabelText("邮箱"), "demo@example.com");
  await user.type(screen.getByLabelText("密码"), "wrong-password");
  await user.click(screen.getByRole("button", { name: "登录" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("邮箱或密码错误。");
  expect(screen.queryByText("练习内容")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "创建账号" }));
  expect(screen.getByLabelText("密码")).toHaveValue("");
  await user.type(screen.getByLabelText("密码"), "new-test-password");
  await user.click(screen.getByRole("button", { name: "注册并登录" }));
  expect(authenticate).toHaveBeenLastCalledWith("register", "demo@example.com", "new-test-password");
  expect(await screen.findByText("练习内容")).toBeInTheDocument();
});

it("restores a valid session and unmounts protected content on expiry", async () => {
  vi.mocked(currentAccount).mockResolvedValue({ email: "demo@example.com" });
  render(<AccountGate>个人报告</AccountGate>);
  expect(await screen.findByText("个人报告")).toBeInTheDocument();
  act(() => { window.dispatchEvent(new Event("mockmirror:expired")); });
  expect(screen.queryByText("个人报告")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "登录" })).toBeInTheDocument();
});
