import { describe, it, expect, vi } from "vitest";

// Must mock before imports
vi.mock("@/services/client", async () => {
  const actual = await vi.importActual<typeof import("@/services/client")>("@/services/client");
  return actual;
});

import { ApiError } from "../client";

describe("ApiError", () => {
  it("从字符串 detail 构造", () => {
    const err = new ApiError(404, 404, "Not found");
    expect(err.message).toBe("Not found");
    expect(err.statusCode).toBe(404);
    expect(err.code).toBe(404);
    expect(err.detail).toBe("Not found");
  });

  it("从对象 detail 构造", () => {
    const detail = { errors: [{ field: "email", msg: "Invalid" }] };
    const err = new ApiError(422, 422, detail);
    expect(err.detail).toEqual(detail);
    expect(err.isValidationError).toBe(true);
  });

  it("isAuthError 检测 401", () => {
    expect(new ApiError(401, 401, "Unauthorized").isAuthError).toBe(true);
    expect(new ApiError(403, 403, "Forbidden").isAuthError).toBe(false);
  });

  it("isForbidden 检测 403", () => {
    expect(new ApiError(403, 403, "Forbidden").isForbidden).toBe(true);
    expect(new ApiError(401, 401, "Unauthorized").isForbidden).toBe(false);
  });

  it("isNotFound 检测 404", () => {
    expect(new ApiError(404, 404, "Not found").isNotFound).toBe(true);
    expect(new ApiError(500, 500, "Error").isNotFound).toBe(false);
  });

  it("isValidationError 检测 422", () => {
    expect(new ApiError(422, 1001, "Validation failed").isValidationError).toBe(true);
    expect(new ApiError(400, 400, "Bad request").isValidationError).toBe(false);
  });

  it("默认消息用于非字符串 detail", () => {
    const err = new ApiError(500, 500, { msg: "boom" });
    expect(err.message).toBe("HTTP 500");
  });

  it("code 默认使用 statusCode", () => {
    const err = new ApiError(503, 503, "Service Unavailable");
    expect(err.code).toBe(503);
  });
});
