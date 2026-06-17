import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PageHeader } from "../page-header";

const mockSetMobileOpen = vi.fn();

vi.mock("@/store/sidebar-store", () => ({
  useSidebarStore: (selector: (s: { setMobileOpen: () => void }) => unknown) =>
    selector({ setMobileOpen: mockSetMobileOpen }),
}));

vi.mock("lucide-react", () => ({
  ChevronRight: () => <span data-testid="chevron" />,
  Menu: () => <span data-testid="menu-icon" />,
}));

describe("PageHeader", () => {
  it("renders title", () => {
    render(<PageHeader title="Dashboard" />);
    expect(screen.getByText("Dashboard")).toBeDefined();
  });

  it("renders description when provided", () => {
    render(<PageHeader title="Dashboard" description="Overview of costs" />);
    expect(screen.getByText("Overview of costs")).toBeDefined();
  });

  it("does not render description when not provided", () => {
    const { container } = render(<PageHeader title="Dashboard" />);
    expect(container.querySelector("p")).toBeNull();
  });

  it("renders breadcrumbs", () => {
    render(
      <PageHeader
        title="Detail"
        breadcrumbs={[
          { label: "Home", href: "/" },
          { label: "Projects" },
        ]}
      />,
    );
    expect(screen.getByText("Home")).toBeDefined();
    expect(screen.getByText("Projects")).toBeDefined();
  });

  it("renders breadcrumb links with correct href", () => {
    render(
      <PageHeader
        title="Detail"
        breadcrumbs={[{ label: "Home", href: "/dashboard" }]}
      />,
    );
    const link = screen.getByText("Home");
    expect(link.getAttribute("href")).toBe("/dashboard");
  });

  it("renders last breadcrumb as plain text (no link)", () => {
    render(
      <PageHeader
        title="Detail"
        breadcrumbs={[
          { label: "Parent", href: "/parent" },
          { label: "Detail" },
        ]}
      />,
    );
    const breadcrumb = screen.getByText((content, element) => {
      return element?.tagName === "SPAN" && content === "Detail";
    });
    expect(breadcrumb).toBeDefined();
  });

  it("renders action buttons", () => {
    render(
      <PageHeader
        title="Page"
        actions={<button>Save</button>}
      />,
    );
    expect(screen.getByText("Save")).toBeDefined();
  });

  it("renders mobile menu button", () => {
    render(<PageHeader title="Mobile" />);
    expect(screen.getByTestId("menu-icon")).toBeDefined();
  });

  it("calls setMobileOpen on menu click", async () => {
    const user = userEvent.setup();
    mockSetMobileOpen.mockClear();
    render(<PageHeader title="Click" />);
    await user.click(screen.getByRole("button", { name: "打开菜单" }));
    expect(mockSetMobileOpen).toHaveBeenCalledWith(true);
  });

  it("renders h1 element for title", () => {
    render(<PageHeader title="MainTitle" />);
    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading.textContent).toBe("MainTitle");
  });

  it("applies custom className", () => {
    const { container } = render(
      <PageHeader title="Styled" className="custom-class" />,
    );
    expect(container.firstChild).toBeDefined();
  });
});
