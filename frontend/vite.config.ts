import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "path";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          // React 核心 — 稳定且极少变动，适合长期缓存
          if (
            id.includes("node_modules/react") ||
            id.includes("node_modules/react-dom") ||
            id.includes("node_modules/scheduler")
          ) {
            return "vendor-react";
          }

          // 图表库 — 体积大 (321KB+)，按需加载
          if (
            id.includes("node_modules/recharts") ||
            id.includes("node_modules/d3-")
          ) {
            return "vendor-charts";
          }

          // 动画库 — 单独分包
          if (id.includes("node_modules/framer-motion")) {
            return "vendor-motion";
          }

          // 数据查询 + 虚拟滚动
          if (
            id.includes("node_modules/@tanstack/react-query") ||
            id.includes("node_modules/@tanstack/react-virtual")
          ) {
            return "vendor-query";
          }

          // UI 组件库 (Base UI / Radix)
          if (id.includes("node_modules/@base-ui") || id.includes("node_modules/@radix-ui")) {
            return "vendor-ui";
          }

          // 图标库 — 数百个小 SVG，合并避免碎片化
          if (id.includes("node_modules/lucide-react")) {
            return "vendor-icons";
          }

          // 其他第三方依赖合并
          if (id.includes("node_modules")) {
            return "vendor-libs";
          }
        },
      },
    },
    // 提升 chunk 大小警告阈值 (默认 500KB)
    chunkSizeWarningLimit: 600,
  },
});
