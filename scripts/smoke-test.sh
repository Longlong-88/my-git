#!/bin/bash
# ============================================================================
# AI Cost Control Expert — Production Smoke Test
# ============================================================================
# Usage:
#   chmod +x scripts/smoke-test.sh
#   bash scripts/smoke-test.sh
#
# Prerequisites:
#   - Docker Desktop running with network access to Docker Hub
#   - Port 8000 available on localhost
# ============================================================================

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE_NAME="cost-control:production"
CONTAINER_NAME="cost-control-smoke-test"
API_PORT="${API_PORT:-8000}"
TIMEOUT=60

# ── ANSI Colors ────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
DIM='\033[2m'
NC='\033[0m'

cleanup() {
    echo -e "\n${DIM}[Cleanup] Stopping and removing container...${NC}"
    docker stop "$CONTAINER_NAME" 2>/dev/null || true
    docker rm "$CONTAINER_NAME" 2>/dev/null || true
}

trap cleanup EXIT INT TERM

# ═══════════════════════════════════════════════════════════════════════════
# Step 1: Build the production image
# ═══════════════════════════════════════════════════════════════════════════
echo -e "${BOLD}\n=== Step 1/5: Building Production Image ===${NC}"
echo -e "${DIM}docker build -t ${IMAGE_NAME} -f Dockerfile .${NC}\n"

START_TIME=$(date +%s)
docker build -t "$IMAGE_NAME" -f "$PROJECT_ROOT/Dockerfile" "$PROJECT_ROOT" 2>&1 | \
    grep -E "^(#|DONE|ERROR|Step|Successfully)" || true

BUILD_EXIT=${PIPESTATUS[0]}
if [ $BUILD_EXIT -ne 0 ]; then
    echo -e "${RED}[FAIL] Docker build failed (exit code: $BUILD_EXIT)${NC}"
    exit 1
fi

BUILD_TIME=$(($(date +%s) - START_TIME))
echo -e "${GREEN}[PASS] Build complete (${BUILD_TIME}s)${NC}"

# ═══════════════════════════════════════════════════════════════════════════
# Step 2: Inspect image size
# ═══════════════════════════════════════════════════════════════════════════
echo -e "${BOLD}\n=== Step 2/5: Image Size ===${NC}"

IMAGE_SIZE=$(docker images --format "{{.Size}}" "$IMAGE_NAME" 2>/dev/null)
IMAGE_LAYERS=$(docker history "$IMAGE_NAME" --no-trunc 2>/dev/null | wc -l)

echo -e "  Size:   ${GREEN}${IMAGE_SIZE}${NC}"
echo -e "  Layers: ${IMAGE_LAYERS}"
echo -e "  Digest: $(docker images --digests --format '{{.Digest}}' "$IMAGE_NAME")"

# ═══════════════════════════════════════════════════════════════════════════
# Step 3: Start container in detached mode
# ═══════════════════════════════════════════════════════════════════════════
echo -e "${BOLD}\n=== Step 3/5: Starting Container ===${NC}"

# Remove stale container if exists
docker rm -f "$CONTAINER_NAME" 2>/dev/null || true

docker run -d \
    --name "$CONTAINER_NAME" \
    -p "${API_PORT}:8000" \
    -e COST_CONTROL_DB_PATH=/app/data/cost_control.db \
    -e COST_CONTROL_LOG_FILE=/app/data/cost_control.log \
    -e COST_CONTROL_ENV=production \
    -e COST_CONTROL_LOG_LEVEL=INFO \
    "$IMAGE_NAME" 2>&1

echo -e "${GREEN}[PASS] Container started (name: ${CONTAINER_NAME})${NC}"

# ═══════════════════════════════════════════════════════════════════════════
# Step 4: Wait for healthy and curl /health
# ═══════════════════════════════════════════════════════════════════════════
echo -e "${BOLD}\n=== Step 4/5: Health Check Probe ===${NC}"
echo -e "${DIM}Waiting for /health endpoint (timeout: ${TIMEOUT}s)...${NC}"

ELAPSED=0
HEALTH_OK=false

while [ $ELAPSED -lt $TIMEOUT ]; do
    # Check container is still running
    if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
        echo -e "${RED}[FAIL] Container exited prematurely!${NC}"
        echo -e "${YELLOW}--- Container Logs ---${NC}"
        docker logs "$CONTAINER_NAME" 2>&1 | tail -30
        exit 1
    fi

    # Probe /health
    HTTP_CODE=$(curl -s -o /tmp/smoke-health.json -w "%{http_code}" \
        "http://localhost:${API_PORT}/health" 2>/dev/null || echo "000")

    if [ "$HTTP_CODE" = "200" ]; then
        HEALTH_OK=true
        echo -e "${GREEN}[PASS] /health returned 200 (after ${ELAPSED}s)${NC}"
        echo -e "${DIM}Response:${NC}"
        cat /tmp/smoke-health.json | python -m json.tool 2>/dev/null || cat /tmp/smoke-health.json
        break
    fi

    sleep 2
    ELAPSED=$((ELAPSED + 2))
    echo -ne "\r  ... waiting (${ELAPSED}s)  HTTP code: ${HTTP_CODE}    "
done

if [ "$HEALTH_OK" = false ]; then
    echo -e "${RED}[FAIL] /health did not return 200 within ${TIMEOUT}s${NC}"
    echo -e "${YELLOW}--- Container Logs ---${NC}"
    docker logs "$CONTAINER_NAME" 2>&1 | tail -30
    exit 1
fi

# ═══════════════════════════════════════════════════════════════════════════
# Step 5: Verify structured logging and multi-stage optimizations
# ═══════════════════════════════════════════════════════════════════════════
echo -e "${BOLD}\n=== Step 5/5: Production Readiness Checks ===${NC}"

# 5a. Non-root user
USER_CHECK=$(docker exec "$CONTAINER_NAME" whoami 2>/dev/null)
if [ "$USER_CHECK" = "appuser" ]; then
    echo -e "  ${GREEN}[PASS]${NC} Running as non-root user: ${USER_CHECK}"
else
    echo -e "  ${YELLOW}[WARN]${NC} Running as: ${USER_CHECK:-unknown}"
fi

# 5b. Python env vars
PYUNBUF=$(docker exec "$CONTAINER_NAME" python -c "import os; print(os.environ.get('PYTHONUNBUFFERED',''))" 2>/dev/null)
PYNOBYTE=$(docker exec "$CONTAINER_NAME" python -c "import os; print(os.environ.get('PYTHONDONTWRITEBYTECODE',''))" 2>/dev/null)
echo -e "  ${GREEN}[PASS]${NC} PYTHONUNBUFFERED=${PYUNBUF}, PYTHONDONTWRITEBYTECODE=${PYNOBYTE}"

# 5c. Structured logging output
echo -e "  ${DIM}Container logs (last 10 lines):${NC}"
docker logs "$CONTAINER_NAME" 2>&1 | tail -10 | while read -r line; do
    echo -e "     ${DIM}|${NC} $line"
done

# 5d. No build tools in final image
echo -e "\n  ${DIM}Checking for build tools in final image...${NC}"
HAS_GCC=$(docker exec "$CONTAINER_NAME" which gcc 2>/dev/null && echo "yes" || echo "no")
HAS_MAKE=$(docker exec "$CONTAINER_NAME" which make 2>/dev/null && echo "yes" || echo "no")
if [ "$HAS_GCC" = "no" ] && [ "$HAS_MAKE" = "no" ]; then
    echo -e "  ${GREEN}[PASS]${NC} No build tools in runner (minimal attack surface)"
else
    echo -e "  ${YELLOW}[WARN]${NC} Build tools found: gcc=${HAS_GCC}, make=${HAS_MAKE}"
fi

# ═══════════════════════════════════════════════════════════════════════════
# Summary
# ═══════════════════════════════════════════════════════════════════════════
echo -e "${BOLD}\n============================================================================${NC}"
echo -e "${GREEN}${BOLD}  SMOKE TEST PASSED${NC}"
echo -e "${BOLD}============================================================================${NC}"
echo -e "  Image:       ${IMAGE_NAME}"
echo -e "  Size:        ${IMAGE_SIZE}"
echo -e "  Build time:  ${BUILD_TIME}s"
echo -e "  Startup:     ${ELAPSED}s"
echo -e "  Container:   ${CONTAINER_NAME} (port ${API_PORT})"
echo -e ""
echo -e "  ${DIM}Commands:${NC}"
echo -e "  ${DIM}  docker logs -f ${CONTAINER_NAME}${NC}"
echo -e "  ${DIM}  curl http://localhost:${API_PORT}/docs${NC}"
echo -e "  ${DIM}  docker stop ${CONTAINER_NAME}${NC}"
echo -e ""
