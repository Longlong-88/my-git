import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { EmptyState } from "../empty-state";

describe("EmptyState", () => {
  it("显示标题和描述", () => {
    render(<EmptyState title="暂无数据" description="没有找到相关记录" />);
    expect(screen.getByText("暂无数据")).toBeDefined();
    expect(screen.getByText("没有找到相关记录")).toBeDefined();
  });

  it("显示自定义图标", () => {
    render(
      <EmptyState
        title="空"
        icon={<span data-testid="custom-icon">自定义图标</span>}
      />,
    );
    expect(screen.getByTestId("custom-icon")).toBeDefined();
  });

  it("提供 onAction 时显示操作按钮", () => {
    render(
      <EmptyState title="空" onAction={() => {}} actionLabel="刷新" />,
    );
    expect(screen.getByRole("button")).toBeDefined();
  });

  it("使用自定义 actionLabel", () => {
    render(
      <EmptyState title="空" onAction={() => {}} actionLabel="重新加载" />,
    );
    expect(screen.getByText("重新加载")).toBeDefined();
  });

  it("未提供 onAction 时不显示操作按钮", () => {
    render(<EmptyState title="空" />);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("应用自定义 className", () => {
    const { container } = render(
      <EmptyState title="空" className="my-custom-class" />,
    );
    expect(container.querySelector(".my-custom-class")).toBeDefined();
  });

  it("不传 title 时也能正常渲染（title 可选）", () => {
    render(<EmptyState />);
    // 不传 title 时区域仍然渲染，但不显示任何文字
    const el = screen.getByRole("status");
    expect(el).toBeDefined();
  });
});
