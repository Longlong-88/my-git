import { create } from "zustand";

const COLLAPSED_KEY = "sidebar_collapsed";

function loadCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSED_KEY) === "true";
  } catch {
    return false;
  }
}

function saveCollapsed(collapsed: boolean): void {
  try {
    localStorage.setItem(COLLAPSED_KEY, String(collapsed));
  } catch {
    // ignore storage errors
  }
}

interface SidebarState {
  collapsed: boolean;
  mobileOpen: boolean;
  toggle: () => void;
  setCollapsed: (collapsed: boolean) => void;
  setMobileOpen: (open: boolean) => void;
}

export const useSidebarStore = create<SidebarState>((set) => ({
  collapsed: loadCollapsed(),
  mobileOpen: false,
  toggle: () => set((s) => {
    const next = !s.collapsed;
    saveCollapsed(next);
    return { collapsed: next };
  }),
  setCollapsed: (collapsed: boolean) => {
    saveCollapsed(collapsed);
    set({ collapsed });
  },
  setMobileOpen: (open: boolean) => set({ mobileOpen: open }),
}));
