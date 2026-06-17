"""seed_rules

Revision ID: 0002
Revises: 0001
Create Date: 2026-06-02

Insert the 8 built-in optimization rules (R1—R8).
"""

from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "0002_seed"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SEED_RULES = [
    ("R1_OverlongPrompts", "prompt_length", 8000.0,
     "Conversation exceeds recommended length. Consider starting a new session to reduce token costs.",
     "medium"),
    ("R2_ProModelForSimpleTasks", "model_selection", 0.3,
     "Pro model being used for potentially simple tasks. Consider switching to Flash for routine operations.",
     "high"),
    ("R3_CacheMissPattern", "cache_miss", 0.1,
     "Low cache hit rate detected. Break large prompts into smaller, cacheable segments.",
     "medium"),
    ("R4_ToolOveruse", "tool_overuse", 50.0,
     "High tool call count in session. Batch operations to reduce round-trips.",
     "medium"),
    ("R5_ReadOnlySessionWaste", "model_selection", 0.0,
     "Read-only session detected. Use local model for code reading tasks.",
     "low"),
    ("R6_RepetitionDetection", "repetition", 3.0,
     "Similar prompts detected in session. Cache or template repeated queries.",
     "low"),
    ("R7_LargeContextRetention", "prompt_length", 100000.0,
     "Very large context detected. Consider archiving and restarting session.",
     "high"),
    ("R8_OffPeakUsage", "usage_pattern", 0.0,
     "Off-peak usage detected. Schedule non-urgent tasks during discount windows.",
     "low"),
]


def upgrade() -> None:
    conn = op.get_bind()
    for rule_name, rule_type, threshold, suggestion, severity in SEED_RULES:
        conn.execute(
            text(
                "INSERT INTO optimization_rules (rule_name, rule_type, threshold, suggestion, severity) "
                "SELECT :rn, :rt, :th, :sg, :sv "
                "WHERE NOT EXISTS (SELECT 1 FROM optimization_rules WHERE rule_name = :rn)"
            ),
            {"rn": rule_name, "rt": rule_type, "th": threshold, "sg": suggestion, "sv": severity},
        )


def downgrade() -> None:
    op.execute("DELETE FROM optimization_rules WHERE id BETWEEN 1 AND 8")
