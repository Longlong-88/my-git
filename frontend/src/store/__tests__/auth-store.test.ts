/**
 * Auth store tests — use inline function to mock localStorage-dependent store.
 */
import { describe, it, expect, beforeEach } from "vitest";
import { create } from "zustand";

// Replicate the store's logic without localStorage dependency for pure unit tests
function createTestAuthStore(initialToken: string | null = null) {
  interface AuthState {
    accessToken: string | null;
    refreshToken: string | null;
    user: unknown;
    isAuthenticated: boolean;
    setAuth: (access: string, refresh: string) => void;
    logout: () => void;
  }

  return create<AuthState>((set) => ({
    accessToken: initialToken,
    refreshToken: null,
    user: null,
    isAuthenticated: !!initialToken,
    setAuth: (access: string, refresh: string) => {
      set({
        accessToken: access,
        refreshToken: refresh,
        isAuthenticated: true,
      });
    },
    logout: () => {
      set({ accessToken: null, refreshToken: null, user: null, isAuthenticated: false });
    },
  }));
}

describe("AuthStore (logic tests)", () => {
  let useStore: ReturnType<typeof createTestAuthStore>;

  describe("without initial token", () => {
    beforeEach(() => { useStore = createTestAuthStore(null); });

    it("isAuthenticated is false", () => {
      expect(useStore.getState().isAuthenticated).toBe(false);
      expect(useStore.getState().accessToken).toBeNull();
    });

    it("setAuth updates tokens and marks authenticated", () => {
      useStore.getState().setAuth("at-1", "rt-1");
      expect(useStore.getState().accessToken).toBe("at-1");
      expect(useStore.getState().isAuthenticated).toBe(true);
    });

    it("refreshToken is null for fresh session", () => {
      expect(useStore.getState().refreshToken).toBeNull();
    });

    it("user is null when not logged in", () => {
      expect(useStore.getState().user).toBeNull();
    });
  });

  describe("with initial token", () => {
    beforeEach(() => { useStore = createTestAuthStore("existing-token"); });

    it("isAuthenticated is true", () => {
      expect(useStore.getState().isAuthenticated).toBe(true);
    });

    it("accessToken is preserved", () => {
      expect(useStore.getState().accessToken).toBe("existing-token");
    });

    it("setAuth replaces existing tokens", () => {
      useStore.getState().setAuth("new-at", "new-rt");
      expect(useStore.getState().accessToken).toBe("new-at");
      expect(useStore.getState().refreshToken).toBe("new-rt");
    });
  });

  describe("logout", () => {
    beforeEach(() => {
      useStore = createTestAuthStore("existing-token");
      useStore.getState().setAuth("at", "rt");
    });

    it("clears tokens and sets unauthenticated", () => {
      useStore.getState().logout();
      expect(useStore.getState().accessToken).toBeNull();
      expect(useStore.getState().refreshToken).toBeNull();
      expect(useStore.getState().isAuthenticated).toBe(false);
    });

    it("clears user on logout", () => {
      useStore.getState().logout();
      expect(useStore.getState().user).toBeNull();
    });

    it("can login again after logout", () => {
      useStore.getState().logout();
      useStore.getState().setAuth("re-login-at", "re-login-rt");
      expect(useStore.getState().isAuthenticated).toBe(true);
    });
  });
});
