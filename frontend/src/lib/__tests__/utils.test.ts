import { describe, it, expect } from "vitest";
import { cn } from "@/lib/utils";

describe("cn", () => {
  it("merges class names", () => {
    expect(cn("a", "b")).toBe("a b");
  });

  it("filters falsy values", () => {
    expect(cn("a", false, undefined, null, "b")).toBe("a b");
  });

  it("handles conditional classes", () => {
    expect(cn("base", true && "active")).toBe("base active");
    expect(cn("base", false && "hidden")).toBe("base");
  });

  it("resolves tailwind conflicts (twMerge)", () => {
    expect(cn("px-4 px-2")).toBe("px-2");
  });

  it("returns empty string for no inputs", () => {
    expect(cn()).toBe("");
  });
});
