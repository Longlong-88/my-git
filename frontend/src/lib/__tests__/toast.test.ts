import { describe, it, expect, vi, beforeEach } from "vitest";
import { notify } from "../toast";

// ---------------------------------------------------------------------------
// Mock sonner toast module — 验证 notify 封装层的调用正确性
// ---------------------------------------------------------------------------
const mockSuccess = vi.fn();
const mockError = vi.fn();
const mockInfo = vi.fn();

vi.mock("sonner", () => ({
  toast: {
    success: (...args: unknown[]) => mockSuccess(...args),
    error: (...args: unknown[]) => mockError(...args),
    info: (...args: unknown[]) => mockInfo(...args),
  },
}));

// 从源码验证的 glassStyles 期望结构（CSS 自定义属性引用不展开）
const expectedGlassStyles = {
  background: "var(--s3-bg)",
  backdropFilter: "var(--s3-blur)",
  WebkitBackdropFilter: "var(--s3-blur)",
  border: "1px solid var(--s3-border)",
  borderRadius: "var(--radius-md)",
  boxShadow: "var(--s3-shadow)",
  color: "var(--foreground)",
  fontSize: "0.875rem",
  padding: "0.75rem 1rem",
  gap: "0.5rem",
};

describe("notify", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  // -- success ----------------------------------------------------------------

  describe("success", () => {
    it("调用 toast.success 并传入正确的 message", () => {
      notify.success("操作成功");
      expect(mockSuccess).toHaveBeenCalledTimes(1);
      expect(mockSuccess).toHaveBeenCalledWith(
        "操作成功",
        expect.objectContaining({ duration: 4000 }),
      );
    });

    it("传入 glassStyles 样式对象和 duration 4000", () => {
      notify.success("保存完成");

      expect(mockSuccess).toHaveBeenCalledWith(
        "保存完成",
        expect.objectContaining({
          style: expectedGlassStyles,
          duration: 4000,
        }),
      );
    });

    it("处理空字符串 message", () => {
      notify.success("");
      expect(mockSuccess).toHaveBeenCalledWith(
        "",
        expect.objectContaining({ duration: 4000 }),
      );
    });
  });

  // -- error -----------------------------------------------------------------

  describe("error", () => {
    it("调用 toast.error 并传入正确的 message", () => {
      notify.error("网络异常");
      expect(mockError).toHaveBeenCalledTimes(1);
      expect(mockError).toHaveBeenCalledWith(
        "网络异常",
        expect.objectContaining({ duration: 6000 }),
      );
    });

    it("传入 glassStyles 样式对象和 duration 6000", () => {
      notify.error("请求超时");

      expect(mockError).toHaveBeenCalledWith(
        "请求超时",
        expect.objectContaining({
          style: expectedGlassStyles,
          duration: 6000,
        }),
      );
    });

    it("处理空字符串 message", () => {
      notify.error("");
      expect(mockError).toHaveBeenCalledWith(
        "",
        expect.objectContaining({ duration: 6000 }),
      );
    });
  });

  // -- info ------------------------------------------------------------------

  describe("info", () => {
    it("调用 toast.info 并传入正确的 message", () => {
      notify.info("正在同步数据");
      expect(mockInfo).toHaveBeenCalledTimes(1);
      expect(mockInfo).toHaveBeenCalledWith(
        "正在同步数据",
        expect.objectContaining({ duration: 4000 }),
      );
    });

    it("传入 glassStyles 样式对象和 duration 4000", () => {
      notify.info("新版本可用");

      expect(mockInfo).toHaveBeenCalledWith(
        "新版本可用",
        expect.objectContaining({
          style: expectedGlassStyles,
          duration: 4000,
        }),
      );
    });

    it("处理空字符串 message", () => {
      notify.info("");
      expect(mockInfo).toHaveBeenCalledWith(
        "",
        expect.objectContaining({ duration: 4000 }),
      );
    });
  });

  // -- independence ----------------------------------------------------------

  describe("方法独立性", () => {
    it("notify.success 只调用 toast.success（不调用 error / info）", () => {
      notify.success("A");
      expect(mockSuccess).toHaveBeenCalledTimes(1);
      expect(mockError).not.toHaveBeenCalled();
      expect(mockInfo).not.toHaveBeenCalled();
    });

    it("notify.error 只调用 toast.error（不调用 success / info）", () => {
      notify.error("B");
      expect(mockSuccess).not.toHaveBeenCalled();
      expect(mockError).toHaveBeenCalledTimes(1);
      expect(mockInfo).not.toHaveBeenCalled();
    });

    it("notify.info 只调用 toast.info（不调用 success / error）", () => {
      notify.info("C");
      expect(mockSuccess).not.toHaveBeenCalled();
      expect(mockError).not.toHaveBeenCalled();
      expect(mockInfo).toHaveBeenCalledTimes(1);
    });
  });
});
