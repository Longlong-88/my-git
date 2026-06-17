import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatusDisplay } from "../status-display";

describe("StatusDisplay", () => {
  it("renders empty variant", () => {
    render(<StatusDisplay variant="empty" title="暂无数据" description="没有找到记录" />);
    expect(screen.getByText("暂无数据")).toBeDefined();
    expect(screen.getByText("没有找到记录")).toBeDefined();
  });

  it("renders error variant with action button", () => {
    render(
      <StatusDisplay
        variant="error"
        title="网络错误"
        description="连接失败"
        onAction={() => {}}
      />,
    );
    expect(screen.getByText("网络错误")).toBeDefined();
    expect(screen.getByText("连接失败")).toBeDefined();
    expect(screen.getByRole("button")).toBeDefined();
  });

  it("renders info variant", () => {
    render(<StatusDisplay variant="info" title="提示" description="" />);
    expect(screen.getByText("提示")).toBeDefined();
  });

  it("does not render action button when onAction not provided", () => {
    render(<StatusDisplay variant="empty" title="空" description="" />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});
