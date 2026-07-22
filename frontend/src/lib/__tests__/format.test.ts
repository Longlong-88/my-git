import { describe, it, expect } from "vitest";
import { formatCurrency, formatTokens, formatPercentage, formatNumber, formatDate } from "../format";

describe("formatCurrency", () => {
  it("formats large values with 2 decimal places", () => {
    expect(formatCurrency(1234.56)).toBe("¥1,234.56");
  });

  it("formats medium values with 3 decimal places", () => {
    expect(formatCurrency(5.1234)).toBe("¥5.123");
  });

  it("formats small values with 4 decimal places", () => {
    expect(formatCurrency(0.01234)).toBe("¥0.0123");
  });

  it("formats zero", () => {
    expect(formatCurrency(0)).toBe("¥0.0000");
  });

  it("handles threshold at 100", () => {
    expect(formatCurrency(100)).toBe("¥100.00");
    expect(formatCurrency(99.99)).toBe("¥99.99");
  });

  it("handles null and undefined safely", () => {
    expect(formatCurrency(null)).toBe("-");
    expect(formatCurrency(undefined)).toBe("-");
  });
});

describe("formatTokens", () => {
  it("formats billions", () => {
    expect(formatTokens(1_500_000_000)).toBe("1.5B");
  });

  it("formats millions", () => {
    expect(formatTokens(2_500_000)).toBe("2.5M");
  });

  it("formats ten-thousands", () => {
    expect(formatTokens(50_000)).toBe("5.0万");
  });

  it("formats small numbers with locale", () => {
    expect(formatTokens(5000)).toBe("5,000");
  });

  it("handles null and undefined safely", () => {
    expect(formatTokens(null)).toBe("-");
    expect(formatTokens(undefined)).toBe("-");
  });
});

describe("formatPercentage", () => {
  it("formats percentage value (already 0-100 from backend)", () => {
    expect(formatPercentage(38.15)).toBe("38.1%");
  });

  it("formats small percentage values", () => {
    expect(formatPercentage(0.1)).toBe("0.1%");
  });

  it("handles zero", () => {
    expect(formatPercentage(0)).toBe("0.0%");
  });

  it("handles null and undefined safely", () => {
    expect(formatPercentage(null)).toBe("-");
    expect(formatPercentage(undefined)).toBe("-");
  });
});

describe("formatNumber", () => {
  it("formats billions", () => {
    expect(formatNumber(2_000_000_000)).toBe("2.0B");
  });

  it("formats millions", () => {
    expect(formatNumber(3_500_000)).toBe("3.5M");
  });

  it("formats normal numbers", () => {
    expect(formatNumber(42)).toBe("42.00");
  });

  it("formats small decimals", () => {
    expect(formatNumber(0.001)).toBe("0.0010");
  });

  it("handles null and undefined safely", () => {
    expect(formatNumber(null)).toBe("-");
    expect(formatNumber(undefined)).toBe("-");
  });
});

describe("formatDate", () => {
  it("extracts date portion from ISO string", () => {
    expect(formatDate("2026-06-04T12:00:00Z")).toBe("2026-06-04");
  });

  it("handles null and undefined safely", () => {
    expect(formatDate(null)).toBe("-");
    expect(formatDate(undefined)).toBe("-");
    expect(formatDate("")).toBe("-");
  });
});
