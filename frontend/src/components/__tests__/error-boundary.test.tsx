import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ErrorBoundary } from "../error-boundary";

function BrokenComponent(): React.ReactElement {
  throw new Error("test crash");
}

// suppress console.error during test
vi.spyOn(console, "error").mockImplementation(() => {});

// mock structured logger
vi.mock("@/lib/structured-logger", () => ({
  logger: { error: vi.fn() },
}));

describe("ErrorBoundary", () => {
  it("renders children when no error", () => {
    render(
      <ErrorBoundary>
        <div>正常内容</div>
      </ErrorBoundary>,
    );
    expect(screen.getByText("正常内容")).toBeDefined();
  });

  it("shows fallback UI when child crashes", () => {
    render(
      <ErrorBoundary>
        <BrokenComponent />
      </ErrorBoundary>,
    );
    expect(screen.getByText("页面加载异常")).toBeDefined();
    expect(screen.getByText("test crash")).toBeDefined();
    expect(screen.getAllByRole("button")).toHaveLength(2);
  });

  it("shows custom fallback when provided", () => {
    render(
      <ErrorBoundary fallback={<div>自定义降级</div>}>
        <BrokenComponent />
      </ErrorBoundary>,
    );
    expect(screen.getByText("自定义降级")).toBeDefined();
  });

  it("displays error ID on crash", () => {
    render(
      <ErrorBoundary>
        <BrokenComponent />
      </ErrorBoundary>,
    );
    const errorId = screen.getByText(/^err_\d+/);
    expect(errorId).toBeDefined();
  });

  it("shows copy details button", () => {
    render(
      <ErrorBoundary>
        <BrokenComponent />
      </ErrorBoundary>,
    );
    expect(screen.getByText("复制详情")).toBeDefined();
  });

  it("resets after clicking retry", async () => {
    const user = userEvent.setup();
    render(
      <ErrorBoundary>
        <BrokenComponent />
      </ErrorBoundary>,
    );
    const retryBtn = screen.getByText("重试").closest("button")!;
    await user.click(retryBtn);
    // After reset, the BrokenComponent throws again, so error state returns
    expect(screen.getByText("页面加载异常")).toBeDefined();
  });
});
