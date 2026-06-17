#!/bin/sh
set -e

mkdir -p /app/data /app/reports

# ── Demo Mode: seed realistic data before first start ──────────────────
if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
    echo "🌱 Seeding demo data (14 days, 3 models, 3 projects)..."
    python /app/scripts/seed_demo_data.py
    echo "✅ Demo data seeded successfully"
fi

# ── Warm the database (creates tables if not already present) ──────────
python -c "from src.core.database import get_db; get_db()" || true

exec "$@"
