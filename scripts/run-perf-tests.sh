#!/bin/sh
# Run k6 performance tests against the API server.
#
# Prerequisites:
#   - Install k6: https://grafana.com/docs/k6/latest/get-started/installation/
#     (choco install k6 / brew install k6 / apt install k6)
#   - API server running (default: http://localhost:8000)
#   - For load test: seed test user first (python scripts/seed_e2e_data.py)
#
# Usage:
#   ./scripts/run-perf-tests.sh              # Run all tests
#   ./scripts/run-perf-tests.sh smoke        # Smoke test only
#   ./scripts/run-perf-tests.sh load         # Load test only
#   ./scripts/run-perf-tests.sh stress       # Stress test only
#
#   # Against a remote server:
#   BASE_URL=https://your-server.com ./scripts/run-perf-tests.sh smoke

set -e

BASE_URL="${BASE_URL:-http://localhost:8000}"
PERF_DIR="tests/performance"
REPORT_DIR="reports/perf"
mkdir -p "$REPORT_DIR"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)

run_test() {
    local test_type="$1"
    local script="${PERF_DIR}/k6-${test_type}.js"
    local report="${REPORT_DIR}/k6-${test_type}_${TIMESTAMP}.json"

    echo "========================================="
    echo "Running: ${test_type} test"
    echo "Target:  ${BASE_URL}"
    echo "Report:  ${report}"
    echo "========================================="

    k6 run \
        --out json="${report}" \
        --env BASE_URL="${BASE_URL}" \
        "${script}"

    echo ""
    echo "Report saved to: ${report}"
    echo ""
}

case "${1:-all}" in
    smoke)
        run_test smoke
        ;;
    load)
        run_test load
        ;;
    stress)
        run_test stress
        ;;
    all)
        run_test smoke
        echo "=== Smoke passed, proceeding to load... ==="
        run_test load
        echo "=== Load passed, proceeding to stress... ==="
        read -p "Run stress test? (y/N) " yn
        case "$yn" in
            [Yy]*) run_test stress ;;
            *) echo "Skipping stress test." ;;
        esac
        ;;
    *)
        echo "Usage: $0 [smoke|load|stress|all]"
        exit 1
        ;;
esac

echo "All performance tests complete."
