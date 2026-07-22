#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════════
# npm 安全审计 — CI 集成脚本
# ══════════════════════════════════════════════════════════════════════════════
#
# 用法:
#   bash config/security/npm-audit-ci.sh          # 审计 + 阻断
#   bash config/security/npm-audit-ci.sh --report # 仅生成报告不阻断
#   bash config/security/npm-audit-ci.sh --fix     # 自动修复 (谨慎使用)
#
# CI 集成 (GitHub Actions / GitLab CI):
#   - name: npm Security Audit
#     run: bash config/security/npm-audit-ci.sh
#
# 退出码:
#   0 — 无已知漏洞 (或低于阈值)
#   1 — 发现高危漏洞 (阻断构建)
#   2 — 审计命令执行失败
#
# 环境变量:
#   NPM_AUDIT_LEVEL   — 阻断阈值 (low | moderate | high | critical), 默认 high
#   NPM_AUDIT_ALL     — 包含开发依赖 (true | false), 默认 false (仅 production)
#   NPM_AUDIT_JSON    — 是否生成 JSON 报告 (true | false), 默认 true
# ══════════════════════════════════════════════════════════════════════════════

set -euo pipefail

# ── 配置 ──────────────────────────────────────────────────────────────────────
AUDIT_LEVEL="${NPM_AUDIT_LEVEL:-high}"
AUDIT_DIR="${NPM_AUDIT_DIR:-frontend}"
AUDIT_INCLUDE_DEV="${NPM_AUDIT_ALL:-false}"
AUDIT_JSON="${NPM_AUDIT_JSON:-true}"
REPORT_DIR="${AUDIT_DIR}/reports/audit"
REPORT_JSON="${REPORT_DIR}/npm-audit-$(date +%Y%m%d-%H%M%S).json"
REPORT_TXT="${REPORT_DIR}/npm-audit-$(date +%Y%m%d-%H%M%S).txt"

# ── 命令行参数 ────────────────────────────────────────────────────────────────
case "${1:-}" in
  --report)  AUDIT_LEVEL="none" ;;  # 仅报告不阻断
  --fix)     npm --prefix "$AUDIT_DIR" audit fix ;;
esac

# ── 目录准备 ──────────────────────────────────────────────────────────────────
mkdir -p "$REPORT_DIR"

# ── 检查 npm 和 node_modules ────────────────────────────────────────────────
if ! command -v npm &>/dev/null; then
  echo "错误: 未找到 npm 命令"
  exit 2
fi

if [ ! -d "$AUDIT_DIR/node_modules" ]; then
  echo "信息: 未找到 node_modules, 正在安装依赖..."
  npm --prefix "$AUDIT_DIR" ci --production
fi

# ── 审计参数构建 ──────────────────────────────────────────────────────────────
AUDIT_ARGS=()
if [ "$AUDIT_INCLUDE_DEV" != "true" ]; then
  AUDIT_ARGS+=("--production")
fi
AUDIT_ARGS+=("--audit-level=$AUDIT_LEVEL")

echo "════════════════════════════════════════════════════════════════════════════"
echo "  npm 安全审计"
echo "  目录:    $AUDIT_DIR"
echo "  阈值:    $AUDIT_LEVEL"
echo "  开发依赖: $AUDIT_INCLUDE_DEV"
echo "  报告:    $REPORT_DIR/"
echo "════════════════════════════════════════════════════════════════════════════"
echo ""

# ── 运行审计 ──────────────────────────────────────────────────────────────────
EXIT_CODE=0

echo "正在对生产依赖进行安全审计..."
npm --prefix "$AUDIT_DIR" audit "${AUDIT_ARGS[@]}" || EXIT_CODE=$?

# ── 生成 JSON 报告 (无论审计是否通过) ──────────────────────────────────────────
if [ "$AUDIT_JSON" = "true" ]; then
  echo "生成 JSON 报告: $REPORT_JSON"
  npm --prefix "$AUDIT_DIR" audit --json > "$REPORT_JSON" 2>/dev/null || true

  # 生成人类可读摘要
  {
    echo "npm 安全审计报告"
    echo "生成时间: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "审计级别: $AUDIT_LEVEL"
    echo "──────────────────────────────────────────────────"
    echo ""
    npm --prefix "$AUDIT_DIR" audit 2>&1 || true
  } > "$REPORT_TXT"
fi

# ── 结果处理 ──────────────────────────────────────────────────────────────────
case $EXIT_CODE in
  0)
    echo ""
    echo "✓ 安全审计通过 — 未发现 ${AUDIT_LEVEL} 级别及以上的漏洞"
    echo ""
    ;;
  1)
    echo ""
    echo "✗ 安全审计失败 — 发现 ${AUDIT_LEVEL} 级别及以上的漏洞！"
    echo "  详细报告: $REPORT_TXT"
    echo "  JSON 报告: $REPORT_JSON"
    echo ""
    echo "  修复建议:"
    echo "    1. 查看漏洞详情: npm --prefix $AUDIT_DIR audit"
    echo "    2. 尝试自动修复: bash $0 --fix"
    echo "    3. 手动升级: npm --prefix $AUDIT_DIR update <package>"
    echo "    4. 如为误报, 在安全策略中记录并忽略"
    echo ""
    ;;
  *)
    echo ""
    echo "✗ 审计命令执行失败 (退出码: $EXIT_CODE)"
    exit 2
    ;;
esac

exit $EXIT_CODE
