import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { AppleSkeleton } from "../ui/apple-skeleton";
import { PageLoading } from "../page-loading";

// Mock @/lib/utils — cn 简单拼接
vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) =>
    args
      .flat()
      .filter(Boolean)
      .join(" "),
}));

// Mock @/components/ui/skeleton — 简单 div 透传 className 和 props
vi.mock("@/components/ui/skeleton", () => ({
  Skeleton: ({ className, ...props }: Record<string, unknown>) => (
    <div
      data-testid="skeleton"
      className={className as string}
      {...props}
    />
  ),
}));

describe("AppleSkeleton", () => {
  it("渲染 text 变体，默认 3 行", () => {
    const { container } = render(<AppleSkeleton />);
    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper).not.toBeNull();
    const skeletons = wrapper.querySelectorAll('[data-testid="skeleton"]');
    expect(skeletons).toHaveLength(3);
    expect(skeletons[2].className).toContain("w-3/4");
    expect(skeletons[0].className).toContain("w-full");
    expect(skeletons[1].className).toContain("w-full");
  });

  it("渲染 text 变体，自定义行数", () => {
    const { container } = render(<AppleSkeleton variant="text" lines={5} />);
    const wrapper = container.firstElementChild as HTMLElement;
    const skeletons = wrapper.querySelectorAll('[data-testid="skeleton"]');
    expect(skeletons).toHaveLength(5);
    expect(skeletons[4].className).toContain("w-3/4");
    for (let i = 0; i < 4; i++) {
      expect(skeletons[i].className).toContain("w-full");
    }
  });

  it("渲染 card 变体", () => {
    const { container } = render(<AppleSkeleton variant="card" />);
    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper).not.toBeNull();
    const skeletons = wrapper.querySelectorAll('[data-testid="skeleton"]');
    expect(skeletons).toHaveLength(3);
    expect(skeletons[0].className).toContain("h-4");
    expect(skeletons[0].className).toContain("w-2/3");
    expect(skeletons[1].className).toContain("h-8");
    expect(skeletons[1].className).toContain("w-1/2");
    expect(skeletons[2].className).toContain("h-3");
    expect(skeletons[2].className).toContain("w-full");
  });

  it("渲染 chart 变体", () => {
    const { container } = render(<AppleSkeleton variant="chart" />);
    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper).not.toBeNull();
    const skeletons = wrapper.querySelectorAll('[data-testid="skeleton"]');
    expect(skeletons).toHaveLength(2);
    expect(skeletons[0].className).toContain("h-4");
    expect(skeletons[1].className).toContain("h-48");
  });

  it("渲染 circle 变体", () => {
    render(<AppleSkeleton variant="circle" />);
    const skeletons = screen.getAllByTestId("skeleton");
    expect(skeletons).toHaveLength(1);
    expect(skeletons[0].className).toContain("size-16");
    expect(skeletons[0].className).toContain("rounded-full");
  });

  it("应用自定义 className", () => {
    const { container } = render(<AppleSkeleton className="custom-class" />);
    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper.className).toContain("custom-class");
  });
});

describe("PageLoading", () => {
  it("渲染包含 AppleSkeleton text 变体 8 行", () => {
    const { container } = render(<PageLoading />);
    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper).not.toBeNull();
    const skeletons = wrapper.querySelectorAll('[data-testid="skeleton"]');
    expect(skeletons).toHaveLength(8);
  });

  it("渲染在 min-h-[60vh] 容器内", () => {
    const { container } = render(<PageLoading />);
    const outerDiv = container.firstChild as HTMLElement;
    expect(outerDiv.className).toContain("min-h-[60vh]");
    expect(outerDiv.className).toContain("flex");
    expect(outerDiv.className).toContain("items-center");
    expect(outerDiv.className).toContain("justify-center");
  });
});
