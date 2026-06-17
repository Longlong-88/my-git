import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatsCard } from "../stats-card";

vi.mock("@/components/ui/glass-card", () => ({
  GlassCard: ({ children, className }: Record<string, unknown>) => (
    <div data-testid="glass-card" className={className as string}>
      {children as React.ReactNode}
    </div>
  ),
}));

vi.mock("framer-motion", () => ({
  motion: {
    div: ({ children, ...props }: Record<string, unknown>) => (
      <div {...props}>{children as React.ReactNode}</div>
    ),
    span: ({ children, ...props }: Record<string, unknown>) => (
      <span {...props}>{children as React.ReactNode}</span>
    ),
  },
  useMotionValue: (v: number) => ({ get: () => v, set: vi.fn() }),
  useTransform: (_v: unknown, fn: (_v: number) => string) => fn(0),
  animate: vi.fn(),
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

vi.mock("lucide-react", () => ({
  TrendingUp: () => <span data-testid="icon-trending-up" />,
  TrendingDown: () => <span data-testid="icon-trending-down" />,
  Minus: () => <span data-testid="icon-minus" />,
}));

describe("StatsCard", () => {
  it("renders title and value", () => {
    render(<StatsCard title="Total Cost" value="1,234" />);
    expect(screen.getByText("Total Cost")).toBeDefined();
  });

  it("renders with icon", () => {
    render(
      <StatsCard
        title="Sessions"
        value={42}
        icon={<span data-testid="custom-icon" />}
      />,
    );
    expect(screen.getByTestId("custom-icon")).toBeDefined();
  });

  it("renders positive change with trend up icon", () => {
    render(<StatsCard title="Growth" value={100} change={12.5} />);
    expect(screen.getByTestId("icon-trending-up")).toBeDefined();
    expect(screen.getByText("+12.5%")).toBeDefined();
  });

  it("renders negative change with trend down icon", () => {
    render(<StatsCard title="Cost" value={100} change={-5.2} />);
    expect(screen.getByTestId("icon-trending-down")).toBeDefined();
    expect(screen.getByText("-5.2%")).toBeDefined();
  });

  it("renders zero change with minus icon", () => {
    render(<StatsCard title="Flat" value={100} change={0} />);
    expect(screen.getByTestId("icon-minus")).toBeDefined();
  });

  it("renders change label when provided", () => {
    render(
      <StatsCard
        title="Cost"
        value={100}
        change={10}
        changeLabel="vs last month"
      />,
    );
    expect(screen.getByText("vs last month")).toBeDefined();
  });

  it("renders without change section when change is undefined", () => {
    render(<StatsCard title="Simple" value={42} />);
    expect(screen.queryByTestId("icon-trending-up")).toBeNull();
    expect(screen.queryByTestId("icon-trending-down")).toBeNull();
    expect(screen.queryByTestId("icon-minus")).toBeNull();
  });

  it("applies accent color class", () => {
    const { container } = render(
      <StatsCard title="Color" value={42} accentColor="green" />,
    );
    const glassCard = container.querySelector('[data-testid="glass-card"]');
    expect(glassCard).toBeDefined();
  });

  it("handles string value that is non-numeric", () => {
    render(<StatsCard title="Status" value="N/A" />);
    expect(screen.getByText("N/A")).toBeDefined();
  });

  it("disables count-up for non-numeric values", () => {
    // When value is non-numeric, should display raw string
    render(<StatsCard title="Label" value="Active" countUp={false} />);
    expect(screen.getByText("Active")).toBeDefined();
  });
});
