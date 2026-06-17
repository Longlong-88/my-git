# ============================================================================
# AI Cost Control Expert — Frontend React Production Dockerfile
# Google Container Best Practices · Multi-Stage Build
# ============================================================================
# Stage 1: Build — 编译 React SPA 静态资源
# Stage 2: Serve — Nginx Alpine 极简镜像 (~25 MB)
# ============================================================================

# ── Stage 1: Build React Frontend ────────────────────────────────────────────
FROM node:22-alpine AS build

# 安全: 使用非 root 用户构建 (Alpine node 镜像默认已含 "node" 用户)
USER node
WORKDIR /home/node/app

# 利用 Docker BuildKit 缓存: 先复制依赖清单, 再安装
COPY --chown=node:node frontend/package.json frontend/package-lock.json ./

# 安装所有依赖 (含 TypeScript / Vite 等 devDependencies, 仅在构建阶段需要)
# 使用淘宝 npm 镜像加速
RUN npm config set registry https://registry.npmmirror.com \
    && npm ci --no-audit --no-fund

# 复制前端源码
COPY --chown=node:node frontend/ ./

# 构建时注入环境变量: 生产环境使用相对路径, 由 Nginx 反向代理到 Backend
ENV VITE_API_BASE_URL=/api/v1

# 编译生产构建 (tsc 类型检查 + Vite 打包)
RUN npm run build

# ── Stage 2: Nginx Runtime ───────────────────────────────────────────────────
FROM nginx:alpine

# 移除默认 nginx 配置
RUN rm -f /etc/nginx/conf.d/default.conf

# 安装 curl (健康检查) 并清理 apk 缓存
RUN apk add --no-cache curl ca-certificates tzdata \
    && rm -rf /var/cache/apk/*

# 复制 SPA 优化的 nginx 配置
COPY frontend/nginx.conf /etc/nginx/nginx.conf

# 复制构建产物 (来自 Stage 1)
COPY --from=build /home/node/app/dist /usr/share/nginx/html

# 创建非 root 用户运行 nginx (nginx:alpine 已有 nginx 用户, uid=101)
# 确保静态文件权限正确
RUN chown -R nginx:nginx /usr/share/nginx/html \
    && chown -R nginx:nginx /var/cache/nginx \
    && chown -R nginx:nginx /var/log/nginx \
    && touch /var/run/nginx.pid \
    && chown -R nginx:nginx /var/run/nginx.pid

USER nginx

# 健康检查: 前端静态页面可达性
HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -sf http://localhost:80/ || exit 1

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
